import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import stock_rank as sr  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "sheet_rs_rank.txt"


def load_sheet():
    rows = [l.split() for l in FIX.read_text().splitlines() if l and not l.startswith("#")]
    return pd.Series([float(a) for a, _ in rows]), [int(b) for _, b in rows]


def test_rs_rank_matches_the_sheet():
    weighted, expected = load_sheet()
    got = sr.sheet_percentrank(weighted).astype(int).tolist()
    diff = [(w, e, g) for w, e, g in zip(weighted, expected, got) if e != g]
    # the fixture holds the weighted return to 2 decimals only, so a few
    # near-ties may land one point apart; nothing may be further out
    assert all(abs(e - g) <= 1 for _, e, g in diff), diff
    assert len(diff) <= len(expected) * 0.02, diff


def test_rank_is_clamped_and_skips_missing():
    r = sr.sheet_percentrank(pd.Series([1.0, 2.0, np.nan, 3.0]))
    assert r.tolist()[:2] == [1, 50] and np.isnan(r[2]) and r[3] == 99


def test_weighted_return_uses_sessions():
    idx = pd.bdate_range("2024-01-01", periods=20)
    close = pd.DataFrame({"A": np.arange(100, 120, dtype=float)}, index=idx)
    w = sr.weighted_returns(close, 19, (2, 5, 10, 15))["A"]
    want = 0.4 * (119 / 117 - 1) + 0.2 * (119 / 114 - 1) + 0.2 * (119 / 109 - 1) + 0.2 * (119 / 104 - 1)
    assert abs(w - want) < 1e-12


def test_status():
    assert sr.status_for([90, 85, 81, 10]) == ("Leading", 3)
    assert sr.status_for([90, 85, 70]) == ("Emerging", 2)
    assert sr.status_for([60, 85, 90]) == ("Fading", 0)
    assert sr.status_for([80, 80, 90]) == ("", 0)  # 80 is not above 80


def test_week_ends():
    idx = pd.bdate_range("2024-06-03", "2024-06-26")  # Mon .. Wed
    pos = sr.week_end_positions(idx, 4)
    assert [idx[p].strftime("%a %d") for p in pos] == ["Wed 26", "Fri 21", "Fri 14", "Fri 07"]


def test_build_market_end_to_end():
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2023-01-02", periods=400)
    syms = [f"S{i:02d}" for i in range(30)]
    bars = {}
    for i, s in enumerate(syms):
        drift = (i - 15) / 4000
        c = 100 * np.exp(np.cumsum(drift + rng.normal(0, 0.002, len(idx))))
        bars[s] = pd.DataFrame({"Close": c, "High": c * 1.01, "Low": c * 0.99, "Volume": 1e5}, index=idx)
    uni = pd.DataFrame({"symbol": syms, "name": syms, "sector": ["A", "B", "C"] * 10})
    m = sr.build_market("india", uni, bars)
    med = m["horizons"]["medium"]
    assert m["count"] == 30 and len(med["dates"]) == sr.HISTORY_WEEKS
    top = med["rows"][0]
    assert top["s"] == "S29" and top["rank"] == 99 and top["status"] == "Leading"
    assert top["tv"] == "NSE:S29"
    assert {s["sec"] for s in med["sectors"]} == {"A", "B", "C"}


def test_global_market_fills_holidays_and_uses_tv_column():
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2023-01-02", periods=400)
    syms = [f"^I{i:02d}" for i in range(12)]
    bars = {}
    for i, s in enumerate(syms):
        c = 100 * np.exp(np.cumsum((i - 6) / 3000 + rng.normal(0, 0.002, len(idx))))
        b = pd.DataFrame({"Close": c, "High": c * 1.01, "Low": c * 0.99, "Volume": 0.0}, index=idx)
        if i % 3 == 0:  # a market with its own holidays, closed on the last day too
            b = b.drop(idx[[100, 250, -1]])
        bars[s] = b
    uni = pd.DataFrame({"symbol": syms, "name": syms, "sector": ["Europe", "Asia"] * 6,
                        "tv": [f"TVC:X{i}" for i in range(12)]})
    m = sr.build_market("global", uni, bars)
    assert m["count"] == 12  # nobody dropped for a holiday
    rows = {r["s"]: r for r in m["horizons"]["medium"]["rows"]}
    assert rows["^I11"]["rank"] == 99 and rows["^I05"]["tv"] == "TVC:X5"


def test_down_status():
    assert sr.down_status_for([10, 15, 5, 30], False) == ("Lagging", 3)
    assert sr.down_status_for([10, 15, 5, 30], True) == ("Weakening", 3)  # above the 200-day
    assert sr.down_status_for([10, 50], False) == ("Weakening", 1)
    assert sr.down_status_for([40, 10], False) == ("Recovering", 0)
    assert sr.down_status_for([40, 60], False) == ("", 0)


def test_zero_prices_from_yahoo_count_as_missing(capsys):
    import json

    import setups as su

    # a flat year, so the stock consolidates and its rise from the low is shown
    idx = pd.bdate_range("2024-01-01", periods=480)
    c = 80 + np.random.default_rng(1).normal(0, 0.15, len(idx))
    b = pd.DataFrame({"Open": c, "Close": c, "High": c * 1.004, "Low": c * 0.996, "Volume": 1e6}, index=idx)
    b.iloc[-30, b.columns.get_loc("Low")] = 0.0
    fixed = sr.drop_bad_prices(b, "AAA")
    assert "AAA" in capsys.readouterr().err
    assert b["Low"].min() == 0 and fixed["Low"].min() > 75  # the input is left alone
    assert fixed["Low"].isna().sum() == 1 and (fixed["Volume"] == b["Volume"]).all()
    a = su.analyse(fixed)
    assert a["cons"] and a["lo"] > 75 and a["up"] < 5
    json.dumps(a, allow_nan=False)


def test_market_with_too_many_missing_closes_is_left_out(tmp_path, monkeypatch, capsys):
    import json

    idx = pd.bdate_range("2023-01-02", periods=400)
    lacking = {"india": 0, "us": 0}

    def fake_download(symbols, suffix):
        key = "india" if suffix == ".NS" else "us"
        out = {}
        for i, s in enumerate(symbols):
            c = 100 + np.sin(np.arange(len(idx)) / (5 + i)) + i / 10
            b = pd.DataFrame({"Open": c, "Close": c, "High": c + 1, "Low": c - 1, "Volume": 1e5}, index=idx)
            out[s] = b.iloc[:-1] if i < lacking[key] else b
        return out

    monkeypatch.setattr(sr, "download_bars", fake_download)
    monkeypatch.setattr(sr, "fno_symbols", set)

    def run():
        out, setups_out = tmp_path / "rank.json", tmp_path / "setups.json"
        sr.main(["--markets", "india,us", "--out", str(out), "--setups-out", str(setups_out)])
        a, b = (json.loads(p.read_text())["markets"] for p in (out, setups_out))
        assert set(a) == set(b)
        return a

    n = len(pd.read_csv(sr.MARKETS["india"]["universe"]))
    lacking["india"] = int(n * 0.05)  # a few missing: ranked without them, as before
    assert run()["india"]["count"] == n - lacking["india"]
    lacking["india"] += 1
    assert set(run()) == {"us"}
    assert "::warning::india" in capsys.readouterr().out


def test_tiny_coins_take_binance_prices_or_are_left_out(monkeypatch, capsys):
    import json

    idx = pd.date_range("2026-01-01", periods=100)
    flat = pd.DataFrame({c: 3e-6 for c in ("Open", "High", "Low", "Close", "Volume")}, index=idx)
    bars = {"BTC-USD": flat * 1e10, "SHIB-USD": flat, "PEPE24478-USD": flat}
    uni = pd.DataFrame({"symbol": list(bars), "tv": ["CRYPTO:BTCUSD", "CRYPTO:SHIBUSD", "CRYPTO:PEPEUSD"]})

    def fake_fetch(url):
        if "symbol=SHIBUSDT" not in url:
            raise OSError("not reachable")
        return json.dumps([[int(d.timestamp() * 1000), "0.00000322", "0.00000323", "0.00000313", "0.00000317", "5", 0]
                           for d in idx.append(idx[-1:] + pd.Timedelta(days=1))]).encode()

    monkeypatch.setattr(sr, "fetch", fake_fetch)
    out = sr.fix_tiny_prices(uni, bars)
    assert list(out) == ["BTC-USD", "SHIB-USD"]
    assert out["BTC-USD"] is bars["BTC-USD"]
    assert out["SHIB-USD"]["Close"].iloc[-1] == 3.17e-6 and out["SHIB-USD"].index.equals(idx)
    assert "::warning::PEPE24478-USD" in capsys.readouterr().out


def test_a_wrong_factor_for_a_few_sessions_is_dropped(capsys):
    idx = pd.bdate_range("2026-01-05", periods=60)
    c = pd.Series(380.0, index=idx) + np.arange(60) / 10
    b = pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c, "Volume": 1.0})
    wrong = b.copy()
    wrong.iloc[30:32, :4] /= 10  # 1306.T, 30 and 31 March 2026
    fixed = sr.drop_spikes(wrong, "1306.T")
    assert fixed["Close"].isna().sum() == 2 and fixed["Low"].min() > 370
    assert wrong["Close"].min() < 40  # the input is left alone
    assert "1306.T: 2 session(s)" in capsys.readouterr().err
    assert sr.drop_spikes(b, "x") is b
    crash = b.copy()
    crash.iloc[30:, :4] /= 10  # stays there: a real move, kept
    assert sr.drop_spikes(crash, "x") is crash
    late = b.copy()
    late.iloc[-1:, :4] /= 10  # no later session to compare with
    assert sr.drop_spikes(late, "x") is late


def test_hand_picked_lists_are_complete():
    import zone_reclaim as zr

    size = {"global": 198, "crypto": 50, "ai": 100, "commodities": 24, "indices": 50}
    assert {k for k, m in sr.MARKETS.items() if m.get("curated")} == set(size)
    for key, n in size.items():
        uni = pd.read_csv(sr.MARKETS[key]["universe"])
        assert list(uni.columns) == ["symbol", "name", "sector", "tv"] and len(uni) == n, key
        assert uni["symbol"].is_unique and uni["name"].is_unique and not uni.isna().any().any(), key
        assert uni["tv"].str.match(r"^[A-Z]+:\S+$").all() and uni["tv"].is_unique, key
        assert key in zr.WEEK_ENDS, key
