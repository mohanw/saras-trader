import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import setups as su  # noqa: E402


def make(tail=(), n=480, seed=1):
    """Flat at 80, a spike to 90 (52-week high) at session 320, a dip to
    77 (52-week low) at 360, flat again, then `tail` closes appended."""
    rng = np.random.default_rng(seed)
    c = 80 + rng.normal(0, 0.15, n)
    c[310:330] += np.concatenate([np.linspace(0, 10, 10), np.linspace(10, 0, 10)])
    c[355:365] -= np.concatenate([np.linspace(0, 3, 5), np.linspace(3, 0, 5)])
    c = np.concatenate([c, np.array(tail, dtype=float)])
    idx = pd.bdate_range("2024-01-01", periods=len(c))
    return pd.DataFrame({"Close": c, "High": c * 1.004, "Low": c * 0.996, "Volume": 1e6}, index=idx)


def test_consolidation_as_in_the_sheet():
    a = su.analyse(make())
    assert a["boh"] and a["cons"]
    assert a["hi"] > 89 and a["lo"] < 78 and a["loD"] > a["hiD"]
    assert 0 <= a["dma"] <= 5 and a["score"] == 1 + a["dma"]
    assert a["off"] < -8 and a["days"] >= 100
    assert a["trig"] is None or a["trig"]["kind"] == "near"


def test_dma_score_counts_averages_below_price():
    a = su.analyse(make(tail=[80.9]))  # a little above every average
    assert a["cons"] and a["dma"] == 5 and a["score"] == 6


def test_not_consolidating_when_far_from_an_average():
    a = su.analyse(make(tail=np.linspace(81, 88, 8)))
    assert not a["cons"] and a["score"] is None


def test_fell_first_is_required():
    b = make()
    b.iloc[:, :3] = b.iloc[:, :3].iloc[::-1].to_numpy()  # low before high
    a = su.analyse(b)
    assert not a["boh"] and a["trig"] is None


def test_breakout_is_found_on_its_first_day():
    a = su.analyse(make(tail=[82.6, 83.0, 83.4]))
    t = a["trig"]
    assert t["kind"] == "breakout"
    assert t["date"] == make(tail=[0, 0, 0]).index[-3].date().isoformat()
    assert 80 < t["level"] < 82.6 and t["baseLow"] < 80 and t["dist"] > 0


def test_breakout_that_falls_back_is_marked():
    a = su.analyse(make(tail=[82.6, 80.0]))
    assert a["trig"]["kind"] == "failed"


def test_rank_confirmation():
    assert su.rank_confirms(60, 5, 40)
    assert not su.rank_confirms(60, 0, 40)
    assert not su.rank_confirms(45, 9, 40)
    assert su.rank_confirms(10, -3, 85)
    assert not su.rank_confirms(None, None, None)


def ranked(rows):
    return {"horizons": {"medium": {"rows": [{"s": s, "rank": r, "chg": c} for s, r, c, _ in rows]},
                         "short": {"rows": [{"s": s, "rank": sr} for s, _, _, sr in rows]}}}


def test_build_setups_states_and_order():
    bars = {"BRK": make(tail=[82.6, 83.0]), "WEAK": make(tail=[82.6, 83.0], seed=2),
            "BASE": make(seed=3), "BASE2": make(tail=[80.9], seed=4)}
    uni = pd.DataFrame({"symbol": list(bars), "name": list(bars), "sector": ["X"] * 4})
    out = su.build_setups(uni, bars, ranked([("BRK", 70, 6, 50), ("WEAK", 30, -2, 20),
                                             ("BASE", 50, 0, 50), ("BASE2", 50, 0, 50)]), "NSE:")
    st = {r["s"]: r["state"] for r in out["trigger"]}
    assert st["BRK"] == "Triggered" and st["WEAK"] == "Unconfirmed"
    assert out["trigger"][0]["s"] == "BRK" and out["trigger"][0]["tv"] == "NSE:BRK"
    cons = out["consolidation"]
    assert {r["s"] for r in cons} >= {"BASE", "BASE2"}
    keys = [(-r["score"], r["off"], r["px"]) for r in cons]
    assert keys == sorted(keys)  # score, then largest fall, then price


def test_small_prices_keep_significant_digits():
    assert su._p(0.0000123456) == 0.00001235 and su._p(12.3456) == 12.35 and su._p(float("nan")) is None
    b = make()
    b[["Close", "High", "Low"]] *= 1e-6  # a small coin
    a = su.analyse(b)
    assert a["cons"] and 0 < a["px"] < 1e-3 and all(x > 0 for x in a["sma"])


def mirrored(tail=()):
    """make() turned upside down: a dip to the 52-week low first, then a
    spike to the 52-week high, then flat (a topping base)."""
    b = make()
    c = 160 - b["Close"].to_numpy()
    c = np.concatenate([c, np.array(tail, dtype=float)])
    idx = pd.bdate_range("2024-01-01", periods=len(c))
    return pd.DataFrame({"Close": c, "High": c * 1.004, "Low": c * 0.996, "Volume": 1e6}, index=idx)


def test_topping_is_the_mirror_of_fell_first():
    a = su.analyse(mirrored())
    assert a["cons"] and a["rose"] and not a["boh"]
    assert a["dscore"] == 1 + a["dma_above"] and a["up"] > 8
    assert a["trig"] is None


def test_breakdown_below_the_base_low():
    a = su.analyse(mirrored(tail=[77.4, 77.0, 76.6]))
    t = a["dtrig"]
    assert t["kind"] == "breakout"  # crossed the line; the page calls it Breakdown
    assert 77.4 < t["level"] < 80 and t["fail"] > 80 and t["dist"] < 0
    assert su.analyse(mirrored(tail=[77.4, 80.0]))["dtrig"]["kind"] == "failed"


def test_rank_confirms_down():
    assert su.rank_confirms_down(40, -3, 50)
    assert not su.rank_confirms_down(40, 2, 50)
    assert not su.rank_confirms_down(60, -3, 50)
    assert su.rank_confirms_down(70, 4, 12)
