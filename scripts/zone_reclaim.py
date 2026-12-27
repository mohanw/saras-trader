"""Saras-Trader Zone Reclaim screen (weekly, up side only).

* zone: the body of a green week at least 1x ATR(14) of the week before,
  valid for ZONE_LIFE weeks; a newer strong week replaces it while it holds
* broken: a weekly close below the zone low
* reclaim: a green week that closes back inside the zone, with Stochastic
  (5,3,3) %K crossing above %D from below OVERSOLD in that week or the one before
* retest: the price comes back to the zone low within RETEST_WEEKS weeks
* it ends at the zone top, at the low of the reclaim week, or after HOLD_WEEKS

Only finished weeks are used. Same rules as the Pine script "Weekly Zone
Reclaim + Stoch" (retest mode). The rules were tested on NSE stocks only; the
other markets use them unchanged (Mohan, 27 Dec 2026).

WEEK_ENDS says when a market's week is over, counted from Monday 00:00 UTC, so
that the job's Friday 11:30 UTC run never takes a session still trading in
Europe or the US for a finished week. Crypto weeks run Monday to Sunday and
need the weekend's bars. India is not listed: its Friday session is over
before every run, so weekly() goes by the bars.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from setups import _p, _r

BODY_ATR, ATR_LEN = 1.0, 14
ZONE_LIFE, RETEST_WEEKS, HOLD_WEEKS = 26, 2, 12
STOCH, OVERSOLD, CROSS_WEEKS = (5, 3, 3), 25, 2
SHOW_ENDED_WEEKS = 2      # keep a finished setup on the page this long
MIN_WEEKS = 60
MIN_PRICE = 0.0001         # coins below this have prices of only 1 to 3 digits, too coarse for weekly levels
WEEK_ENDS = {"us": pd.Timedelta(days=4, hours=22), "global": pd.Timedelta(days=4, hours=22),
             "crypto": pd.Timedelta(days=7), "ai": pd.Timedelta(days=4, hours=22),
             "commodities": pd.Timedelta(days=4, hours=22), "indices": pd.Timedelta(days=4, hours=22)}
STATES = ("Reclaimed", "Retested", "Zone broken", "Reached zone top", "Failed", "No retest", "Timed out")


def weekly(bars: pd.DataFrame, today: dt.date | None = None, ends: pd.Timedelta | None = None,
           now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Daily bars to finished weeks, dated by their first session. `ends` is the
    market's WEEK_ENDS value (compared with `now`, UTC); without it a week is
    over with its Friday bar, or from the Saturday on."""
    b = bars.sort_index()
    b = b.dropna(subset=["Open", "High", "Low", "Close"])
    if b.empty:
        return b
    idx = b.index.tz_localize(None) if b.index.tz is not None else b.index
    b = b.set_axis(idx)
    g = b.groupby(idx.to_period("W-SUN"))
    w = g.agg(Open=("Open", "first"), High=("High", "max"), Low=("Low", "min"), Close=("Close", "last"))
    w["first"] = g.apply(lambda x: x.index[0])
    last = idx[-1]
    today = today or dt.datetime.now(dt.timezone.utc).date()
    week_over = last.dayofweek >= 4 or today > w.index[-1].end_time.date() - dt.timedelta(days=2)
    if ends is not None:
        now = now or pd.Timestamp.now(tz="UTC").tz_localize(None)
        week_over = now >= w.index[-1].start_time + ends
    if not week_over:
        w = w.iloc[:-1]
    return w.set_index("first")


def _indicators(w: pd.DataFrame):
    o, h, l, c = (w[x].to_numpy(float) for x in ("Open", "High", "Low", "Close"))
    pc = np.r_[np.nan, c[:-1]]
    tr = np.fmax(h - l, np.fmax(abs(h - pc), abs(l - pc)))
    atr = np.full(len(c), np.nan)
    atr[ATR_LEN - 1] = tr[:ATR_LEN].mean()
    for i in range(ATR_LEN, len(c)):
        atr[i] = (atr[i - 1] * (ATR_LEN - 1) + tr[i]) / ATR_LEN
    n, ks, ds = STOCH
    lo, hi = w["Low"].rolling(n).min(), w["High"].rolling(n).max()
    k = (100 * (w["Close"] - lo) / (hi - lo)).rolling(ks).mean()
    return o, h, l, c, atr, k.to_numpy(), k.rolling(ds).mean().to_numpy()


def run(w: pd.DataFrame) -> tuple[list[dict], dict | None]:
    """Every reclaim setup in order, and the zone now waiting for a reclaim."""
    if len(w) < ATR_LEN + 2:
        return [], None
    o, h, l, c, atr, k, d = _indicators(w)
    zone = None           # {"low", "high", "bar", "broken"}
    cur = None            # the setup being followed
    setups: list[dict] = []
    since_cross = 99

    def end(i, state, price):
        cur.update(state=state, end=i, exit=price)

    for i in range(1, len(w)):
        ended = False
        if cur is not None:
            lvl, fail, top = cur["level"], cur["fail"], cur["top"]
            if cur["retest"] is not None and i - cur["retest"] > HOLD_WEEKS:
                end(i, "Timed out", o[i]); ended = True
            else:
                p = o[i]
                if cur["retest"] is None and p <= lvl:
                    cur.update(retest=i, entry=p)
                if cur["retest"] is not None and p <= fail:
                    end(i, "Failed", p); ended = True
                elif cur["retest"] is not None and p >= top:
                    end(i, "Reached zone top", p); ended = True
                else:
                    # same path inside a bar as TradingView: the nearer extreme first
                    for q in ((h[i], l[i], c[i]) if h[i] - o[i] < o[i] - l[i] else (l[i], h[i], c[i])):
                        if cur["retest"] is None and q <= lvl <= p:
                            cur.update(retest=i, entry=lvl); p = lvl
                        if cur["retest"] is not None:
                            if q < p and q <= fail:
                                end(i, "Failed", fail); ended = True; break
                            if q > p and q >= top:
                                end(i, "Reached zone top", top); ended = True; break
                        p = q
        cross = k[i] > d[i] and k[i - 1] <= d[i - 1] and min(k[i - 1], d[i - 1]) < OVERSOLD
        since_cross = 0 if cross else since_cross + 1
        if zone and i - zone["bar"] > ZONE_LIFE:
            zone = None
        idle = cur is None
        green = c[i] > o[i]
        signal = bool(zone and zone["broken"] and idle and green and zone["low"] < c[i] < zone["high"]
                      and since_cross < CROSS_WEEKS)
        if signal:
            cur = {"bar": i, "level": zone["low"], "top": zone["high"], "fail": l[i],
                   "retest": None, "entry": None, "end": None, "exit": None, "state": "Reclaimed"}
            setups.append(cur)
            zone["broken"] = False
        elif zone and c[i] < zone["low"]:
            zone["broken"] = True
        elif zone and zone["broken"] and c[i] >= zone["high"]:
            zone = None
        if green and c[i] - o[i] >= BODY_ATR * atr[i - 1] and idle and not signal and not (zone and zone["broken"]):
            zone = {"low": o[i], "high": c[i], "bar": i, "broken": False}
        if cur is not None and not signal:
            if ended:
                cur = None
            elif cur["retest"] is not None:
                cur["state"] = "Retested"
            elif i - cur["bar"] >= RETEST_WEEKS:
                end(i, "No retest", None)
                cur = None
    return setups, (zone if zone and zone["broken"] and cur is None else None)


def analyse(bars: pd.DataFrame, today: dt.date | None = None, ends: pd.Timedelta | None = None,
            now: pd.Timestamp | None = None) -> dict | None:
    """The stock's row for the page, or None when there is nothing to show."""
    w = weekly(bars, today, ends, now)
    if len(w) < MIN_WEEKS:
        return None
    setups, waiting = run(w)
    n = len(w) - 1
    px = float(bars["Close"].dropna().iloc[-1])
    day = lambda i: None if i is None else w.index[i].date().isoformat()  # noqa: E731
    s = setups[-1] if setups else None
    if s and (s["end"] is None or n - s["end"] < SHOW_ENDED_WEEKS):
        level, top, fail, state = s["level"], s["top"], s["fail"], s["state"]
        date, retest = day(s["bar"]), day(s["retest"])
    elif waiting:
        level, top, fail, state = waiting["low"], waiting["high"], None, "Zone broken"
        date = retest = None
    else:
        return None
    return {"state": state, "date": date, "retest": retest, "level": level, "top": top, "fail": fail,
            "px": px, "dist": (px / level - 1) * 100, "week": day(n)}


def build_zone(universe: pd.DataFrame, bars: dict[str, pd.DataFrame], ranked: dict, tv,
               today: dt.date | None = None, ends: pd.Timedelta | None = None,
               now: pd.Timestamp | None = None) -> list[dict]:
    """The page's rows for one market: stocks in today's ranking only, by
    state, then by medium-term Stock Rank (highest first, no rank last).
    `ranked` and `tv` are as in setups.build_setups."""
    info = universe.set_index("symbol")
    med = {r["s"]: r for r in ranked["horizons"]["medium"]["rows"]}
    sho = {r["s"] for r in ranked["horizons"]["short"]["rows"]}
    rows = []
    for s, b in bars.items():
        if s not in med and s not in sho:
            continue  # not in today's ranking (stale price)
        if b["Close"].dropna().iloc[-1] < MIN_PRICE:
            continue
        a = analyse(b, today, ends, now)
        if a is None:
            continue
        rows.append({
            "s": s, "n": str(info.at[s, "name"]), "sec": str(info.at[s, "sector"]),
            "tv": tv(s, info) if callable(tv) else tv + s.replace("-", "."),
            **({"fno": bool(info.at[s, "fno"])} if "fno" in info.columns else {}),
            **a, "level": _p(a["level"]), "top": _p(a["top"]), "fail": _p(a["fail"]), "px": _p(a["px"]),
            "dist": _r(a["dist"], 1), "rank": med.get(s, {}).get("rank"),
        })
    rows.sort(key=lambda r: (STATES.index(r["state"]), -(r["rank"] or 0), r["s"]))
    return rows
