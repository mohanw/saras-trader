"""Saras-Trader Consolidation and Smart Trigger screens.

Consolidation follows Mohan's "SP500 Consolidated Breakout Strategy" sheet
as it is:

* BOH: the 52-week low came after the 52-week high (the stock fell first)
* consolidating: the 5, 20, 50, 100 and 200-day averages all sit within 5%
  of the price (sheet: price*0.95 < average < price*1.05)
* DMA score: how many of those five averages are below the price (0..5)
* score = BOH (0 or 1) + DMA score, so 0..6; the sheet lists consolidating
  stocks sorted by score, then by distance from the 52-week high (largest
  fall first), then by price

Smart Trigger adds the confirmation the sheet does not have (review of
13 Dec 2026):

* base: at least BASE_MIN_DAYS of the BASE_WINDOW sessions before the
  breakout day passed the consolidation test, and the stock fell first
* breakout: a close above the highest high of that base window, within the
  last FRESH_DAYS sessions, and the price is still above that level
* rank: the Stock Rank confirms (medium-term rank at least 50 and up on the
  week, or short-term rank above 80)

Run through stock_rank.py, which already has every stock's prices.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

SMAS = (5, 20, 50, 100, 200)
BAND = 0.05
BASE_WINDOW = 20
BASE_MIN_DAYS = 10
FRESH_DAYS = 5
NEAR_PCT = 3.0
RANK_MIN = 50
SHORT_RANK_ABOVE = 80
MIN_SESSIONS = 200 + BASE_WINDOW + FRESH_DAYS


def _r(x, nd=2):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), nd)


def _p(x):
    """A price: 2 decimals, or 4 significant digits below 1 (small coins)."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    x = float(x)
    return round(x, 2) if abs(x) >= 1 else float(f"{x:.4g}")


def consolidating(close: pd.Series) -> pd.Series:
    """True on each session where all five averages are within 5% of the close."""
    ok = pd.Series(True, index=close.index)
    for n in SMAS:
        a = close.rolling(n).mean()
        ok &= (close * (1 - BAND) < a) & (close * (1 + BAND) > a)
    return ok


def year_extremes(high: pd.Series, low: pd.Series):
    """52-week high and low with their dates (the sheet looks back 52*7 days)."""
    start = high.index[-1] - pd.Timedelta(days=52 * 7)
    h, lo = high.loc[start:].dropna(), low.loc[start:].dropna()
    return h.max(), h.idxmax(), lo.min(), lo.idxmin()


def analyse(bars: pd.DataFrame) -> dict | None:
    """Consolidation figures and Smart Trigger state for one stock."""
    b = bars.sort_index()
    c = b["Close"].dropna()
    if len(c) < MIN_SESSIONS:
        return None
    b = b.loc[c.index]
    h = b["High"] if "High" in b else c
    lo = b["Low"] if "Low" in b else c
    v = b["Volume"] if "Volume" in b else pd.Series(np.nan, index=c.index)
    px = float(c.iloc[-1])
    smas = [float(c.iloc[-n:].mean()) for n in SMAS]
    hi, hi_d, lw, lw_d = year_extremes(h, lo)
    boh = bool(lw_d > hi_d)
    cons = consolidating(c)
    now = bool(cons.iloc[-1])
    dma = sum(a < px for a in smas)
    days = 0
    for x in cons.iloc[::-1]:
        if not x:
            break
        days += 1

    out = {
        "px": _p(px), "sma": [_p(a) for a in smas],
        "hi": _p(hi), "hiD": hi_d.date().isoformat(), "lo": _p(lw), "loD": lw_d.date().isoformat(),
        "boh": boh, "cons": now, "dma": dma, "score": (int(boh) + dma) if now else None,
        "off": _r((px / hi - 1) * 100, 1), "days": days,
        "trig": None,
    }
    rose = bool(hi_d > lw_d)
    above = sum(a > px for a in smas)
    out.update({"rose": rose, "dma_above": above, "dscore": (int(rose) + above) if now else None,
                "up": _r((px / lw - 1) * 100, 1), "dtrig": None})
    if boh:
        out["trig"] = trigger(c, h, lo, v, cons, now, up=True)
    if rose:
        out["dtrig"] = trigger(c, h, lo, v, cons, now, up=False)
    return out


def trigger(c, h, lo, v, cons, now: bool, up: bool) -> dict | None:
    """Smart Trigger on one side. Up: a close above the base top. Down: a
    close below the base low. `level` is the line crossed, `fail` the other
    side of the base (where the setup fails)."""
    t = len(c) - 1
    found = None
    for d in range(t - FRESH_DAYS + 1, t + 1):  # earliest crossing in the fresh window
        win = slice(d - BASE_WINDOW, d)
        top, bottom = float(h.iloc[win].max()), float(lo.iloc[win].min())
        level = top if up else bottom
        crossed = float(c.iloc[d]) > level if up else float(c.iloc[d]) < level
        if int(cons.iloc[win].sum()) >= BASE_MIN_DAYS and crossed:
            found = (d, level, bottom if up else top)
            break
    px = float(c.iloc[-1])
    if found:
        d, level, fail = found
        vol_avg = v.iloc[max(0, d - 50):d].mean()
        still = px > level if up else px < level
        return {
            "kind": "breakout" if still else "failed",
            "date": c.index[d].date().isoformat(),
            "level": _p(level), "fail": _p(fail), **({"baseLow": _p(fail)} if up else {}),
            "vol": _r(v.iloc[d] / vol_avg, 1) if vol_avg and not math.isnan(vol_avg) and vol_avg > 0 else None,
            "dist": _r((px / level - 1) * 100, 1),
        }
    win = slice(t - BASE_WINDOW + 1, t + 1)
    top, bottom = float(h.iloc[win].max()), float(lo.iloc[win].min())
    level, fail = (top, bottom) if up else (bottom, top)
    gap = (level / px - 1) * 100 if up else (px / level - 1) * 100
    if now and int(cons.iloc[win].sum()) >= BASE_MIN_DAYS and gap <= NEAR_PCT:
        return {"kind": "near", "date": None, "level": _p(level), "fail": _p(fail),
                **({"baseLow": _p(fail)} if up else {}), "vol": None, "dist": _r((px / level - 1) * 100, 1)}
    return None


def rank_confirms_down(m_rank, m_chg, s_rank) -> bool:
    """Down side: medium-term rank at most 50 and lower than last week, or the
    short-term rank below 20."""
    if s_rank is not None and s_rank < 100 - SHORT_RANK_ABOVE:
        return True
    return m_rank is not None and m_rank <= RANK_MIN and m_chg is not None and m_chg < 0


def rank_confirms(m_rank, m_chg, s_rank) -> bool:
    if s_rank is not None and s_rank > SHORT_RANK_ABOVE:
        return True
    return m_rank is not None and m_rank >= RANK_MIN and m_chg is not None and m_chg > 0


def build_setups(universe: pd.DataFrame, bars: dict[str, pd.DataFrame], ranked: dict, tv) -> dict:
    """`ranked` is the market's Stock Rank result (build_market output);
    `tv` is a TradingView prefix, or a function (symbol, info) -> symbol."""
    info = universe.set_index("symbol")
    med = {r["s"]: r for r in ranked["horizons"]["medium"]["rows"]}
    sho = {r["s"]: r for r in ranked["horizons"]["short"]["rows"]}
    cons_rows, trig_rows, top_rows, down_rows = [], [], [], []
    for s, b in bars.items():
        if s not in med and s not in sho:
            continue  # not in today's ranking (stale price)
        a = analyse(b)
        if a is None:
            continue
        base = {"s": s, "n": str(info.at[s, "name"]), "sec": str(info.at[s, "sector"]),
                "tv": tv(s, info) if callable(tv) else tv + s.replace("-", "."), "px": a["px"], "off": a["off"],
                **({"fno": bool(info.at[s, "fno"])} if "fno" in info.columns else {})}
        m, sh = med.get(s, {}), sho.get(s, {})
        if a["cons"]:
            cons_rows.append({**base, "sma": a["sma"], "hi": a["hi"], "hiD": a["hiD"], "lo": a["lo"],
                              "loD": a["loD"], "boh": a["boh"], "dma": a["dma"], "score": a["score"],
                              "days": a["days"], "rank": m.get("rank")})
            top_rows.append({**base, "sma": a["sma"], "hi": a["hi"], "hiD": a["hiD"], "lo": a["lo"],
                             "loD": a["loD"], "rose": a["rose"], "dma": a["dma_above"], "score": a["dscore"],
                             "up": a["up"], "days": a["days"], "rank": m.get("rank")})
        tg = a["trig"]
        if tg:
            ok = rank_confirms(m.get("rank"), m.get("chg"), sh.get("rank"))
            state = {"breakout": "Triggered" if ok else "Unconfirmed", "failed": "Back in base",
                     "near": "Near trigger"}[tg["kind"]]
            trig_rows.append({**base, **tg, "state": state, "rank": m.get("rank"), "chg": m.get("chg"),
                              "srank": sh.get("rank"), "confirm": ok, "score": a["score"]})
        tg = a["dtrig"]
        if tg:
            ok = rank_confirms_down(m.get("rank"), m.get("chg"), sh.get("rank"))
            state = {"breakout": "Breakdown" if ok else "Unconfirmed", "failed": "Back in base",
                     "near": "Near breakdown"}[tg["kind"]]
            down_rows.append({**base, **tg, "state": state, "rank": m.get("rank"), "chg": m.get("chg"),
                              "srank": sh.get("rank"), "confirm": ok, "score": a["dscore"]})
    cons_rows.sort(key=lambda r: (-r["score"], r["off"], r["px"]))
    order = {"Triggered": 0, "Unconfirmed": 1, "Near trigger": 2, "Back in base": 3}
    trig_rows.sort(key=lambda r: (order[r["state"]], -(r["rank"] or 0), r["s"]))
    # Topping: rose first, sorted by score, then the largest rise from the low
    top_rows.sort(key=lambda r: (-r["score"], -r["up"], r["px"]))
    dorder = {"Breakdown": 0, "Unconfirmed": 1, "Near breakdown": 2, "Back in base": 3}
    down_rows.sort(key=lambda r: (dorder[r["state"]], r["rank"] if r["rank"] is not None else 100, r["s"]))
    return {"consolidation": cons_rows, "trigger": trig_rows, "topping": top_rows, "breakdown": down_rows}


METHOD = {
    "smas": list(SMAS), "band": BAND, "baseWindow": BASE_WINDOW, "baseMinDays": BASE_MIN_DAYS,
    "freshDays": FRESH_DAYS, "nearPct": NEAR_PCT, "rankMin": RANK_MIN, "shortRankAbove": SHORT_RANK_ABOVE,
    "down": {"lagging": "rank below 20 at three week ends and below the 200-day average",
             "topping": "52-week high after the low, all five averages within 5%",
             "breakdown": "base, then a close below the base low; rank <= 50 and falling, or short rank < 20"},
}
