import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import zone_reclaim as zr  # noqa: E402

# InterGlobe Aviation (INDIGO), weekly, 2 May to 13 October 2023, after a quiet lead-in.
INDIGO = """2031 2236.95 2022 2158.85|2170 2304.75 2161 2234.6|2240 2332.95 2222.4 2266.8|2264.95 2327 2255 2323.35
2327.6 2413.75 2315.4 2385.75|2393 2488 2376 2462.75|2485 2485 2331.1 2429.5|2445 2508.95 2420.55 2475.05
2452 2658.3 2444.85 2626.9|2626 2714.9 2585.2 2631.05|2641 2745.1 2617.35 2657.95|2650 2735 2642.8 2678.65
2668.05 2703.9 2506.45 2617|2614.95 2650 2430.1 2512.9|2529.35 2599 2472.05 2515.9|2515.95 2571.9 2405 2454.3
2458.8 2516.4 2431.7 2458.15|2479.1 2510.5 2403 2438.9|2461.7 2509 2430 2473.5|2490 2515 2383 2391.45
2405 2419.6 2346.05 2355.55|2360 2411.95 2333.35 2381.2|2385 2568.95 2367.05 2535.5|2498.05 2629.75 2440.3 2607.5"""


def weeks():
    rows = [[2000, 2050, 1950, 2000]] * 20 + [[float(x) for x in r.split()] for r in INDIGO.replace("\n", "|").split("|")]
    return pd.DataFrame(rows, columns=["Open", "High", "Low", "Close"],
                        index=pd.date_range(end="2023-10-09", periods=len(rows), freq="W-MON"))


def test_indigo_2023():
    s, _ = zr.run(weeks())
    s = [x for x in s if x["level"] == 2452]
    assert [x["state"] for x in s] == ["Failed", "Reached zone top"]
    assert s[0]["fail"] == 2430 and s[1]["fail"] == 2367.05
    assert s[1]["top"] == 2626.9 and s[1]["entry"] == 2452


def test_a_new_reclaim_waits_for_its_retest():
    s, waiting = zr.run(weeks().iloc[:-1])
    assert s[-1]["state"] == "Reclaimed" and s[-1]["retest"] is None and waiting is None


def test_a_broken_zone_is_reported_before_the_reclaim():
    _, waiting = zr.run(weeks().iloc[:-2])
    assert waiting and waiting["low"] == 2452 and waiting["high"] == 2626.9


def test_an_unfinished_week_is_left_out():
    idx = pd.bdate_range("2023-10-02", "2023-10-11")  # ends on a Wednesday
    b = pd.DataFrame({"Open": 1.0, "High": 2.0, "Low": 0.5, "Close": 1.5}, index=idx)
    assert len(zr.weekly(b, dt.date(2023, 10, 11))) == 1
    assert len(zr.weekly(b, dt.date(2023, 10, 14))) == 2
    assert len(zr.weekly(b.loc[:"2023-10-06"], dt.date(2023, 10, 6))) == 1


def daily(w):
    """Five sessions a week that add up to the weekly candle."""
    rows, idx = [], []
    for d, (o, h, lo, c) in zip(w.index, w[["Open", "High", "Low", "Close"]].to_numpy()):
        for i, r in enumerate([(o, o, o, o), (o, h, o, o), (o, o, lo, o), (o, c, c, c), (c, c, c, c)]):
            rows.append((r[0], max(r), min(r), r[3]))
            idx.append(d + pd.Timedelta(days=i))
    return pd.DataFrame(rows, columns=["Open", "High", "Low", "Close"], index=pd.DatetimeIndex(idx))


def test_rows_for_the_page():
    w = weeks()
    w = pd.concat([w.iloc[:1].set_axis([w.index[0] - pd.Timedelta(weeks=k)]) for k in range(20, 0, -1)] + [w])
    bars = {"A": daily(w.iloc[:-1]), "B": daily(w.iloc[:-2]), "C": daily(w.iloc[:-1]), "D": daily(w.iloc[:-1]),
            "OLD": daily(w.iloc[:-1])}
    uni = pd.DataFrame({"symbol": list(bars), "name": "Name", "sector": "Sec", "fno": True})
    ranked = {"horizons": {"medium": {"rows": [{"s": "A", "rank": 40}, {"s": "B", "rank": 99}, {"s": "C", "rank": 70}]},
                           "short": {"rows": [{"s": x} for x in "ABCD"]}}}
    rows = zr.build_zone(uni, bars, ranked, "NSE:")
    # by state, then rank (none last); a stock that is not ranked today is left out
    assert [(r["s"], r["state"], r["rank"]) for r in rows] == [
        ("C", "Reclaimed", 70), ("A", "Reclaimed", 40), ("D", "Reclaimed", None), ("B", "Zone broken", 99)]
    c, b = rows[0], rows[-1]
    assert c["level"] == 2452 and c["top"] == 2626.9 and c["fail"] == 2367.05 and c["date"] == "2023-10-02"
    assert c["dist"] == 3.4 and c["tv"] == "NSE:C" and c["fno"] is True and c["retest"] is None
    assert b["fail"] is None and b["date"] is None
    json.dumps(rows, allow_nan=False)


def test_each_market_has_its_own_week_end():
    ts = pd.Timestamp
    idx = pd.bdate_range("2026-12-07", "2026-12-18")  # two weeks, the last bar on a Friday
    b = pd.DataFrame({"Open": 1.0, "High": 2.0, "Low": 0.5, "Close": 1.5}, index=idx)
    us = zr.WEEK_ENDS["us"]
    # Friday 11:30 UTC: Europe is still trading, so the week is not finished; at 22:30 it is
    assert len(zr.weekly(b, ends=us, now=ts("2026-12-18 11:30"))) == 1
    assert len(zr.weekly(b, ends=us, now=ts("2026-12-18 22:30"))) == 2
    # a holiday on the Friday
    assert len(zr.weekly(b.iloc[:-1], ends=us, now=ts("2026-12-18 22:30"))) == 2
    assert "india" not in zr.WEEK_ENDS


def test_crypto_weeks_end_on_sunday():
    ts = pd.Timestamp
    idx = pd.date_range("2026-12-07", "2026-12-20")  # two weeks of seven days
    b = pd.DataFrame({"Open": 1.0, "High": 2.0, "Low": 0.5, "Close": 1.5}, index=idx)
    b.loc["2026-12-13", ["Low", "Close"]] = [0.1, 1.9]
    end = zr.WEEK_ENDS["crypto"]
    assert len(zr.weekly(b, ends=end, now=ts("2026-12-20 12:00"))) == 1  # Sunday still trading
    w = zr.weekly(b, ends=end, now=ts("2026-12-21 11:30"))
    assert len(w) == 2 and w["Close"].iloc[0] == 1.9 and w["Low"].iloc[0] == 0.1  # the weekend counts


def test_prices_too_small_for_yahoo_are_left_out():
    w = weeks()
    w = pd.concat([w.iloc[:1].set_axis([w.index[0] - pd.Timedelta(weeks=k)]) for k in range(20, 0, -1)] + [w])
    bars = {"A": daily(w.iloc[:-1]), "PEPE-USD": daily(w.iloc[:-1]) * 1e-9}
    uni = pd.DataFrame({"symbol": list(bars), "name": "Name", "sector": "Sec"})
    ranked = {"horizons": {"medium": {"rows": [{"s": s, "rank": 50} for s in bars]}, "short": {"rows": []}}}
    assert [r["s"] for r in zr.build_zone(uni, bars, ranked, "")] == ["A"]
