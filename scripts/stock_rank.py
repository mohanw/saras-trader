"""Saras-Trader Stock Rank: momentum (relative strength) ranking for the
India and US top 200.

The maths follows Mohan's "Research Ranking Nifty 750 Filter v7" sheets:

* return over four lookbacks, blended 40 / 20 / 20 / 20 (shortest first)
* percentile rank of that blend across the market, like Google Sheets'
  PERCENTRANK, rounded and clamped to 1..99 ("RS Rank")
* "Leading" (the sheet's "Speed") = rank above 80 now and at the two
  previous week ends

Differences from the sheet, on purpose:
* lookbacks count trading sessions, not calendar days, so holidays never
  break a row
* past weekly ranks are recomputed from the price history every run, so
  nothing is pasted by hand

Run:  python scripts/stock_rank.py            (downloads, writes data/stock-rank.json
                                               and data/setups.json, see setups.py
                                               and zone_reclaim.py)
      python scripts/stock_rank.py --refresh-universe
The download needs `yfinance`; the ranking functions only need pandas/numpy.
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import math
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = DATA / "stock-rank.json"
SETUPS_OUT = DATA / "setups.json"

WEIGHTS = (0.4, 0.2, 0.2, 0.2)
HORIZONS = {
    # Weekly Research Ranking v7 "Revised": 2, 5, 10, 15 days
    "short": {"label": "Short term", "lookbacks": (2, 5, 10, 15)},
    # Research Ranking Nifty 750 v7: 3, 6, 9, 12 months
    "medium": {"label": "Medium term", "lookbacks": (63, 126, 189, 252)},
}
LEADING_ABOVE = 80
LAGGING_BELOW = 20
FNO = DATA / "fno-india.csv"
HISTORY_WEEKS = 8
MIN_SESSIONS = 60
# Early in the morning (IST) Yahoo often has no close yet for many NSE stocks.
# Below this share of stocks with the latest close, the market is left out of
# the upload and the app keeps the ranking it has.
MIN_LATEST_SHARE = 0.95
# Yahoo rounds coin prices to 6 decimals. Below this price that leaves only one
# or two digits, so these coins take their prices from Binance (8 decimals).
TINY_PRICE = 0.0001
# A close this many times higher or lower than the one before, back near the
# old level within SPIKE_DAYS sessions, is a data error (see drop_spikes).
SPIKE_FACTOR = 3
SPIKE_DAYS = 5

MARKETS = {
    "india": {
        "name": "India 200",
        "index": "Nifty 200",
        "universe": DATA / "universe-india.csv",
        "yahoo_suffix": ".NS",
        "tv_prefix": "NSE:",
    },
    "us": {
        "name": "US 200",
        "index": "Top 200 S&P 500 stocks by market value",
        "universe": DATA / "universe-us.csv",
        "yahoo_suffix": "",
        "tv_prefix": "",
    },
    "global": {
        "name": "Global 200",
        "index": "Hand-picked world, sector and theme indices (ETFs where Yahoo has no index)",
        "universe": DATA / "universe-global.csv",
        "yahoo_suffix": "",
        "tv_prefix": "",
        # markets keep different holidays: carry a close over a few
        # missing sessions so returns compare the same dates
        "ffill": 5,
        # the list is chosen by hand, never downloaded
        "curated": True,
    },
    "crypto": {
        "name": "Crypto 50",
        "index": "50 large crypto assets by market value, without stablecoins (chosen by hand, in US dollars)",
        "universe": DATA / "universe-crypto.csv",
        "yahoo_suffix": "",
        "tv_prefix": "",
        "curated": True,
        # crypto trades every day: keep weekday closes so look-backs count
        # the same sessions (and months) as the other markets
        "weekdays": True,
    },
    "ai": {
        "name": "AI 100",
        "index": "100 large companies behind AI, from chips to robots (chosen by hand)",
        "universe": DATA / "universe-ai.csv",
        "yahoo_suffix": "",
        "tv_prefix": "",
        "ffill": 5,  # listed in several countries, each with its own holidays
        "curated": True,
    },
    "commodities": {
        "name": "Commodities",
        "index": "Single-commodity funds in US dollars (chosen by hand)",
        # funds, not futures: a continuous future jumps when the contract changes
        "universe": DATA / "universe-commodities.csv",
        "yahoo_suffix": "",
        "tv_prefix": "",
        "ffill": 5,
        "curated": True,
    },
    "indices": {
        "name": "World Indices 50",
        "index": "50 stock market indices (funds where Yahoo has no index), each in its own currency",
        "universe": DATA / "universe-indices.csv",
        "yahoo_suffix": "",
        "tv_prefix": "",
        "ffill": 5,
        "curated": True,
    },
}


def tv_symbol(cfg: dict, info: pd.DataFrame, s: str) -> str:
    """TradingView symbol: the universe file's `tv` column when it has one."""
    if "tv" in info.columns and isinstance(info.at[s, "tv"], str) and info.at[s, "tv"]:
        return info.at[s, "tv"]
    return cfg["tv_prefix"] + s.replace("-", ".")

UA = {"User-Agent": "Mozilla/5.0 (compatible; saras-trader-stock-rank/1.0)"}


# ---------------------------------------------------------------- maths

def sheet_percentrank(values: pd.Series) -> pd.Series:
    """RS Rank exactly as the sheet: ROUND(PERCENTRANK(range, x)*100),
    0 -> 1 and 100 -> 99. PERCENTRANK = (values below x) / (n - 1),
    rounded to three decimals (checked against the sheet's own numbers in
    tests/fixtures). Missing values get no rank; the sheet gave them 11."""
    v = values.dropna()
    n = len(v)
    out = pd.Series(np.nan, index=values.index, dtype=float)
    if n < 2:
        return out
    arr = np.sort(v.to_numpy())
    below = np.searchsorted(arr, v.to_numpy(), side="left")
    pct = np.floor(below / (n - 1) * 1000 + 0.5 + 1e-9) / 1000
    r = np.floor(pct * 100 + 0.5)  # ROUND half away from zero (pct >= 0)
    r = np.where(r <= 0, 1, np.where(r >= 100, 99, r))
    out.loc[v.index] = r
    return out


def weighted_returns(close: pd.DataFrame, at: int, lookbacks) -> pd.Series:
    """Weighted return of every column at row `at` (an integer position)."""
    total = pd.Series(0.0, index=close.columns)
    now = close.iloc[at]
    for w, lb in zip(WEIGHTS, lookbacks):
        if at - lb < 0:
            return pd.Series(np.nan, index=close.columns)
        then = close.iloc[at - lb]
        total = total + w * (now / then - 1)
    return total


def week_end_positions(index: pd.DatetimeIndex, weeks: int) -> list[int]:
    """Row positions of the last session of each week, newest first. The
    newest is the latest row even when its week is not over (live rank,
    like the sheet's current column)."""
    pos = [len(index) - 1]
    weeks_seen = index.to_period("W-FRI")
    cur = weeks_seen[-1]
    for i in range(len(index) - 2, -1, -1):
        if weeks_seen[i] != cur:
            pos.append(i)
            cur = weeks_seen[i]
            if len(pos) >= weeks:
                break
    return pos


def down_status_for(hist: list, above200) -> tuple[str, int]:
    """The Down side of status_for: "Lagging" = rank below 20 now and at the
    two previous week ends, and price below the 200-day average;
    "Weakening" = below 20 now for less than that; "Recovering" = below 20
    last week, not now."""
    def cold(x):
        return x is not None and not (isinstance(x, float) and math.isnan(x)) and x < LAGGING_BELOW

    weeks = 0
    for x in hist:
        if cold(x):
            weeks += 1
        else:
            break
    if weeks >= 3 and above200 is not True:
        return "Lagging", weeks
    if weeks >= 1:
        return "Weakening", weeks
    if len(hist) > 1 and cold(hist[1]):
        return "Recovering", 0
    return "", 0


def status_for(hist: list) -> tuple[str, int]:
    """hist[0] is the current rank, hist[1] last week end, ..."""
    def hot(x):
        return x is not None and not (isinstance(x, float) and math.isnan(x)) and x > LEADING_ABOVE

    weeks = 0
    for x in hist:
        if hot(x):
            weeks += 1
        else:
            break
    if weeks >= 3:
        return "Leading", weeks
    if weeks >= 1:
        return "Emerging", weeks
    if len(hist) > 1 and hot(hist[1]):
        return "Fading", 0
    return "", 0


def sma(close: pd.Series, n: int) -> float:
    s = close.dropna()
    return float(s.iloc[-n:].mean()) if len(s) >= n else float("nan")


def long_view(close: pd.Series, high: pd.Series, low: pd.Series) -> bool:
    """Ranking Nifty 750 Filter Strategy: the 52-week low came after the
    52-week high, and price is within 5% of the 5/20/50/100/200-day SMAs."""
    c = close.dropna()
    if len(c) < 200:
        return False
    last = c.iloc[-1]
    year = c.index[-1] - pd.Timedelta(days=364)
    h = high.loc[year:].dropna()
    lo = low.loc[year:].dropna()
    if h.empty or lo.empty:
        return False
    if not h.idxmax() < lo.idxmin():
        return False
    return all(abs(last / sma(c, n) - 1) < 0.05 for n in (5, 20, 50, 100, 200))


def rank_market(close: pd.DataFrame, lookbacks, weeks: int = HISTORY_WEEKS):
    """Returns (dates newest first, DataFrame of ranks: columns = dates)."""
    close = close.sort_index()
    positions = week_end_positions(close.index, weeks)
    cols = {}
    for p in positions:
        cols[close.index[p]] = sheet_percentrank(weighted_returns(close, p, lookbacks))
    ranks = pd.DataFrame(cols)
    return [d.date().isoformat() for d in ranks.columns], ranks


def closes(key: str, bars: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Closing prices of a market, one column per symbol."""
    close = pd.DataFrame({s: b["Close"] for s, b in bars.items()}).sort_index()
    close = close.dropna(how="all")
    if MARKETS[key].get("ffill"):
        close = close.ffill(limit=MARKETS[key]["ffill"])
    return close


def latest_missing(key: str, bars: dict[str, pd.DataFrame]) -> int:
    """How many symbols have no close for the market's latest session."""
    return int(closes(key, bars).iloc[-1].isna().sum())


def build_market(key: str, universe: pd.DataFrame, bars: dict[str, pd.DataFrame]) -> dict:
    cfg = MARKETS[key]
    close = closes(key, bars)
    # a stock missing the latest session would get a stale rank: drop it
    fresh = close.iloc[-1].notna()
    close = close.loc[:, fresh]
    info = universe.set_index("symbol")

    extras = {}
    for s in close.columns:
        b = bars[s].sort_index()
        c = b["Close"]
        turnover = (b["Close"] * b.get("Volume", np.nan)).iloc[-20:].median()
        sma200 = sma(c, 200)
        extras[s] = {
            "above200": bool(c.dropna().iloc[-1] > sma200) if not math.isnan(sma200) else None,
            "longView": long_view(c, b.get("High", c), b.get("Low", c)),
            "turnover": None if pd.isna(turnover) else float(turnover),
            "off52wHigh": round(float(c.dropna().iloc[-1] / c.dropna().iloc[-252:].max() - 1) * 100, 1),
        }

    horizons = {}
    for hk, h in HORIZONS.items():
        dates, ranks = rank_market(close, h["lookbacks"])
        rows = []
        for s in close.columns:
            hist = [None if pd.isna(x) else int(x) for x in ranks.loc[s].tolist()]
            if hist[0] is None:
                continue
            status, weeks = status_for(hist)
            dstatus, dweeks = down_status_for(hist, extras[s]["above200"])
            prev = hist[1] if len(hist) > 1 else None
            rows.append({
                "s": s,
                "n": str(info.at[s, "name"]),
                "sec": str(info.at[s, "sector"]),
                "rank": hist[0],
                "chg": None if prev is None else hist[0] - prev,
                "hist": hist,
                "status": status,
                "dstatus": dstatus,
                "dweeks": dweeks,
                "weeks": weeks,
                "tv": tv_symbol(cfg, info, s),
                **({"fno": bool(info.at[s, "fno"])} if "fno" in info.columns else {}),
                **extras[s],
            })
        rows.sort(key=lambda r: (-r["rank"], r["s"]))
        df = pd.DataFrame(rows)
        sectors = (
            df.groupby("sec")["rank"].agg(["mean", "count"]).reset_index()
            .assign(lead=lambda x: x["sec"].map(df[df.status == "Leading"].groupby("sec").size()).fillna(0).astype(int))
            .sort_values("mean", ascending=False)
        )
        prev_leading = {r["s"] for r in rows if len(r["hist"]) > 3 and all(
            x is not None and x > LEADING_ABOVE for x in r["hist"][1:4])}
        now_leading = {r["s"] for r in rows if r["status"] == "Leading"}
        # Down side: below 20 at the three week ends before (200-day check left
        # out for past weeks, which only the latest bar has)
        prev_lagging = {r["s"] for r in rows if len(r["hist"]) > 3 and all(
            x is not None and x < LAGGING_BELOW for x in r["hist"][1:4])}
        now_lagging = {r["s"] for r in rows if r["dstatus"] == "Lagging"}
        horizons[hk] = {
            "label": h["label"],
            "lookbacks": list(h["lookbacks"]),
            "dates": dates,
            "rows": rows,
            "sectors": [
                {"sec": r.sec, "avg": round(float(r["mean"]), 1), "count": int(r["count"]), "leading": int(r.lead)}
                for _, r in sectors.iterrows()
            ],
            "entered": sorted(now_leading - prev_leading),
            "exited": sorted(prev_leading - now_leading),
            "dentered": sorted(now_lagging - prev_lagging),
            "dexited": sorted(prev_lagging - now_lagging),
        }
    return {
        "name": cfg["name"],
        "index": cfg["index"],
        "asOf": close.index[-1].date().isoformat(),
        "count": int(close.shape[1]),
        "horizons": horizons,
    }


# ---------------------------------------------------------------- data

def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def fno_symbols() -> set[str]:
    """NSE stocks with futures and options (the Down side in India lists only
    these, since a stock can be sold short overnight only through F&O). Tries
    NSE's lot-size file on every run and keeps data/fno-india.csv as the
    fallback."""
    try:
        raw = fetch("https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv").decode("utf-8", "replace")
        syms = set()
        for line in raw.splitlines()[1:]:
            cells = [c.strip() for c in line.split(",")]
            if len(cells) > 1 and cells[1] and cells[1].upper() != "SYMBOL":
                syms.add(cells[1])
        syms -= {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50"}
        if len(syms) > 100:
            pd.DataFrame({"symbol": sorted(syms)}).to_csv(FNO, index=False)
            return syms
        print(f"fno list: only {len(syms)} symbols, keeping the saved list", file=sys.stderr)
    except Exception as e:  # noqa: BLE001
        print(f"fno list: download failed ({e}), keeping the saved list", file=sys.stderr)
    return set(pd.read_csv(FNO)["symbol"]) if FNO.exists() else set()


def refresh_universe_india() -> pd.DataFrame:
    raw = None
    for url in (
        "https://nsearchives.nseindia.com/content/indices/ind_nifty200list.csv",
        "https://www.niftyindices.com/IndexConstituent/ind_nifty200list.csv",
    ):
        try:
            raw = fetch(url)
            break
        except Exception as e:  # noqa: BLE001
            print(f"india universe: {url} failed: {e}", file=sys.stderr)
    if raw is None:
        raise RuntimeError("could not download the Nifty 200 list")
    df = pd.read_csv(io.BytesIO(raw))
    return pd.DataFrame({
        "symbol": df["Symbol"].str.strip(),
        "name": df["Company Name"].str.strip(),
        "sector": df["Industry"].str.strip(),
    })


def refresh_universe_us() -> pd.DataFrame:
    import yfinance as yf

    raw = fetch("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv")
    df = pd.read_csv(io.BytesIO(raw))
    df["symbol"] = df["Symbol"].str.strip().str.replace(".", "-", regex=False)
    caps = {}
    for s in df["symbol"]:
        try:
            caps[s] = float(yf.Ticker(s).fast_info["market_cap"] or 0)
        except Exception:  # noqa: BLE001
            caps[s] = 0.0
    df["cap"] = df["symbol"].map(caps)
    # one row per company: Alphabet A and C, Fox A and B ... count once
    df["company"] = df["Security"].str.replace(r"\s*\(Class [A-Z]\)", "", regex=True)
    df = df.sort_values("cap", ascending=False).drop_duplicates("company").head(200)
    return pd.DataFrame({"symbol": df["symbol"], "name": df["Security"], "sector": df["GICS Sector"]})


def drop_bad_prices(b: pd.DataFrame, name: str) -> pd.DataFrame:
    """Yahoo sometimes sends a price of 0 for one session (25 Dec 2026: a low
    of 0, so the rise from the 52-week low became infinite and the whole
    update failed). A price that is not above zero counts as missing."""
    b = b.copy()
    for col in ("Open", "High", "Low", "Close"):
        if col not in b:
            continue
        bad = b[col].notna() & ~((b[col] > 0) & np.isfinite(b[col]))
        if bad.any():
            days = ", ".join(d.date().isoformat() for d in b.index[bad][:5])
            print(f"bad price {name}: {col} not above zero on {int(bad.sum())} session(s) ({days}), ignored",
                  file=sys.stderr)
            b[col] = b[col].where(~bad)
    return b


def drop_spikes(b: pd.DataFrame, name: str) -> pd.DataFrame:
    """Yahoo sometimes gets a few sessions wrong by a whole factor. The TOPIX
    ETF (1306.T) showed a tenth of its price on 30 and 31 March 2026, around a
    10:1 split, which gave it false ranks and a false 52-week low. Such
    sessions count as missing."""
    c = b["Close"].dropna()
    v = c.to_numpy()
    bad: list[int] = []
    i = 1
    while i < len(v):
        if 1 / SPIKE_FACTOR <= v[i] / v[i - 1] <= SPIKE_FACTOR:
            i += 1
            continue
        back = next((j for j in range(i + 1, min(i + SPIKE_DAYS, len(v) - 1) + 1)
                     if 0.75 <= v[j] / v[i - 1] <= 1 / 0.75), None)
        if back is None:
            i += 1  # the new level holds: a real move, left alone
            continue
        bad += range(i, back)
        i = back + 1
    if not bad:
        return b
    days = c.index[bad]
    print(f"price spike {name}: {len(days)} session(s) from {days[0].date().isoformat()} ignored", file=sys.stderr)
    b = b.copy()
    b.loc[days, [x for x in ("Open", "High", "Low", "Close") if x in b]] = np.nan
    return b


def download_bars(symbols: list[str], suffix: str) -> dict[str, pd.DataFrame]:
    import yfinance as yf

    tickers = [s + suffix for s in symbols]
    raw = yf.download(tickers, period="2y", interval="1d", auto_adjust=True,
                      group_by="ticker", threads=True, progress=False)
    out = {}
    for s, t in zip(symbols, tickers):
        try:
            b = raw[t].dropna(how="all")
        except KeyError:
            b = pd.DataFrame()
        if b.empty:
            # a batch download can drop a symbol (e.g. yfinance's cache
            # "database is locked"): try it once more on its own
            try:
                b = yf.download(t, period="2y", interval="1d", auto_adjust=True,
                                progress=False, multi_level_index=False).dropna(how="all")
            except Exception as e:  # noqa: BLE001
                print(f"retry {t} failed: {e}", file=sys.stderr)
                continue
        b = drop_spikes(drop_bad_prices(b, t), t)
        # recent listings still get a short-term rank; the medium-term
        # rank needs a year of prices and is left empty until then
        if len(b) >= MIN_SESSIONS:
            out[s] = b
        else:
            print(f"skip {t}: {len(b)} sessions", file=sys.stderr)
    return out


def binance_bars(symbol: str) -> pd.DataFrame:
    """Two years of daily candles (UTC days, like Yahoo's) from Binance's
    public market data."""
    raw = json.loads(fetch(f"https://data-api.binance.vision/api/v3/klines?symbol={symbol}&interval=1d&limit=731"))
    b = pd.DataFrame([r[1:6] for r in raw], columns=["Open", "High", "Low", "Close", "Volume"], dtype=float)
    b.index = pd.to_datetime([r[0] for r in raw], unit="ms")
    return b


def fix_tiny_prices(universe: pd.DataFrame, bars: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Replace the candles of coins under TINY_PRICE with Binance's. A coin
    Binance can't give is left out: no rank is better than one made from
    rounded prices."""
    tv = universe.set_index("symbol")["tv"]
    out = {}
    for s, b in bars.items():
        if b["Close"].dropna().iloc[-1] < TINY_PRICE:
            pair = tv[s].split(":")[1] + "T"  # CRYPTO:SHIBUSD -> SHIBUSDT
            try:
                # never a day newer than Yahoo's last one: that day would be
                # missing for every other coin
                b = drop_bad_prices(binance_bars(pair), pair).loc[:b.index[-1]]
                if len(b) < MIN_SESSIONS:
                    raise ValueError(f"only {len(b)} sessions")
            except Exception as e:  # noqa: BLE001
                print(f"::warning::{s}: no Binance prices ({e}), so this coin is left out")
                continue
            print(f"{s}: prices from Binance ({pair}), {len(b)} days")
        out[s] = b
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh-universe", action="store_true")
    ap.add_argument("--markets", default=",".join(MARKETS))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--setups-out", default=str(SETUPS_OUT))
    args = ap.parse_args(argv)
    import setups
    import zone_reclaim

    DATA.mkdir(exist_ok=True)
    result = {"generated": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
              "method": {"weights": list(WEIGHTS), "leadingAbove": LEADING_ABOVE,
                         "horizons": {k: list(v["lookbacks"]) for k, v in HORIZONS.items()}},
              "markets": {}}
    screens = {"generated": result["generated"], "method": setups.METHOD, "markets": {}}
    for key in args.markets.split(","):
        cfg = MARKETS[key]
        path = cfg["universe"]
        if not cfg.get("curated") and (args.refresh_universe or not path.exists()):
            uni = refresh_universe_india() if key == "india" else refresh_universe_us()
            uni.to_csv(path, index=False)
        uni = pd.read_csv(path)
        if key == "india":
            fno = fno_symbols()
            uni["fno"] = uni["symbol"].isin(fno)
            print(f"india: {int(uni['fno'].sum())} of {len(uni)} stocks have F&O")
        bars = download_bars(uni["symbol"].tolist(), cfg["yahoo_suffix"])
        if key == "crypto":
            bars = fix_tiny_prices(uni, bars)
        all_days = bars  # Zone Reclaim needs crypto's weekends for its weekly candles
        if cfg.get("weekdays"):
            bars = {s: b[b.index.dayofweek < 5] for s, b in bars.items()}
        if len(bars) < 0.8 * len(uni):
            raise RuntimeError(f"{key}: only {len(bars)} of {len(uni)} symbols downloaded")
        missing = latest_missing(key, bars)
        if missing > (1 - MIN_LATEST_SHARE) * len(bars):
            print(f"::warning::{key}: {missing} of {len(bars)} stocks have no latest close yet, "
                  "so this market is left out and the app keeps its last ranking")
            continue
        result["markets"][key] = build_market(key, uni, bars)
        m = result["markets"][key]
        print(f"{key}: {m['count']} stocks as of {m['asOf']}")
        found = setups.build_setups(uni, bars, m, lambda s, info: tv_symbol(cfg, info, s))
        screens["markets"][key] = {"name": m["name"], "index": m["index"], "asOf": m["asOf"],
                                   "count": m["count"], **found}
        print(f"{key}: {len(found['consolidation'])} consolidating, {len(found['trigger'])} on Smart Trigger")
        zone = zone_reclaim.build_zone(uni, all_days, m, lambda s, info: tv_symbol(cfg, info, s),
                                       ends=zone_reclaim.WEEK_ENDS.get(key))
        screens["markets"][key]["zone"] = zone
        print(f"{key}: {len(zone)} on Zone Reclaim")

    if not result["markets"]:
        raise RuntimeError("no market has complete prices")
    Path(args.out).write_text(json.dumps(result, separators=(",", ":"), allow_nan=False))
    Path(args.setups_out).write_text(json.dumps(screens, separators=(",", ":"), allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
