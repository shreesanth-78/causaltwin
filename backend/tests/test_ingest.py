import numpy as np
import pandas as pd
import pytest

from causaltwin.ingest import (
    DEFAULT_EVENT_KINDS,
    CausalFrame,
    from_simulation,
    from_tables,
    read_csv,
    to_tables,
)
from causaltwin.simulator import SCENARIOS, Event, Scenario, simulate


@pytest.fixture(scope="module")
def sim_frame():
    sc = Scenario(
        "ingest",
        (Event("deploy", 100, 160, 0.8, "d"), Event("config_push", 300, 330, 0.5, "c")),
        n_steps=480,
    )
    return from_simulation(simulate(sc, seed=3))


def test_from_simulation_roles_and_alignment(sim_frame):
    assert sim_frame.events == DEFAULT_EVENT_KINDS
    assert sim_frame.outcome == "outage"
    assert "traffic_rps" in sim_frame.metrics and "outage" not in sim_frame.metrics
    assert set(sim_frame.roles.values()) == {"metric", "event", "outcome"}
    assert len(sim_frame) == 480
    deploy = sim_frame.data["deploy"]
    assert deploy.iloc[99] == 0 and deploy.iloc[100] == 0.8 and deploy.iloc[160] == 0
    assert list(sim_frame.event_log["kind"]) == ["deploy", "config_push"]


def test_wide_timestamp_tables_resample_interpolate_and_map_events():
    ts = pd.date_range("2026-01-01 00:00", periods=60, freq="1min")
    metrics = pd.DataFrame({"timestamp": ts, "cpu": np.arange(60.0), "lat": np.arange(60.0) * 2})
    metrics = metrics.drop(index=[10, 11, 12])  # short gap -> interpolated
    events = pd.DataFrame(
        {
            "kind": ["deploy", "deploy"],
            "start": ["2026-01-01 00:05:30", "2026-01-01 00:06:00"],
            "end": ["2026-01-01 00:08:00", "2026-01-01 00:07:00"],
            "magnitude": [0.4, 0.9],
        }
    )
    frame = from_tables(metrics, events)
    assert len(frame) == 60
    assert frame.data["cpu"].iloc[11] == pytest.approx(11.0)
    dep = frame.data["deploy"]
    # Bin 00:05 overlaps the first event (from 00:05:30); 00:06 takes the max of both.
    assert dep.iloc[4] == 0 and dep.iloc[5] == 0.4 and dep.iloc[6] == 0.9 and dep.iloc[7] == 0.4
    assert dep.iloc[8] == 0
    assert (frame.data["traffic_spike"] == 0).all()  # kind without records still present
    assert frame.metrics == ("cpu", "lat")


def test_long_format_equals_wide_and_long_gaps_are_dropped():
    steps = np.arange(30)
    wide = pd.DataFrame({"timestamp": steps, "a": steps * 1.0, "b": steps * 3.0})
    wide = wide[(wide.timestamp < 10) | (wide.timestamp > 20)]  # 10-step gap > max_gap
    long = wide.melt(id_vars="timestamp", var_name="metric", value_name="value")
    f_wide = from_tables(wide, freq=None)
    f_long = from_tables(long, freq=None)
    pd.testing.assert_frame_equal(f_wide.data, f_long.data)
    assert 15 not in f_wide.data.index and 9 in f_wide.data.index


def test_outcome_column_is_binary():
    ts = pd.date_range("2026-01-01", periods=4, freq="30s")
    metrics = pd.DataFrame({"timestamp": ts, "m": [1.0, 2, 3, 4], "outage": [0, 1, 0, 0]})
    frame = from_tables(metrics, outcome="outage")
    assert frame.outcome == "outage" and list(frame.data["outage"]) == [1.0, 0.0]


def test_csv_round_trip(sim_frame, tmp_path):
    metrics, events = to_tables(sim_frame)
    metrics.to_csv(tmp_path / "m.csv", index=False)
    events.to_csv(tmp_path / "e.csv", index=False)
    back = read_csv(str(tmp_path / "m.csv"), str(tmp_path / "e.csv"), freq=None, outcome="outage")
    cols = list(sim_frame.columns)
    np.testing.assert_allclose(back.data[cols].to_numpy(), sim_frame.data[cols].to_numpy())


def test_event_log_validation():
    metrics = pd.DataFrame({"timestamp": range(5), "m": range(5)})
    with pytest.raises(ValueError, match="missing columns"):
        from_tables(metrics, pd.DataFrame({"kind": ["deploy"], "start": [1]}), freq=None)


def test_frame_validation():
    df = pd.DataFrame({"a": [1.0, np.nan], "e": [0.0, 1.0]})
    with pytest.raises(ValueError, match="NaN"):
        CausalFrame(df, ("a",), ("e",))
    with pytest.raises(ValueError, match="two roles"):
        CausalFrame(df.fillna(0), ("a",), ("a",))
    with pytest.raises(ValueError, match="missing"):
        CausalFrame(df.fillna(0), ("a", "zz"), ())


def test_windows_cover_series_and_slice_event_log(sim_frame):
    wins = list(sim_frame.windows(200, 150))
    assert [s for s, _ in wins] == [0, 150, 280]  # last window aligned to the end
    assert all(len(w) == 200 for _, w in wins)
    assert list(wins[1][1].event_log["kind"]) == ["deploy", "config_push"]  # deploy ends at 160
    assert list(wins[2][1].event_log["kind"]) == ["config_push"]
    assert list(sim_frame.windows(1000, 10))[0][1] is sim_frame


def test_for_discovery_scaling_dropping_and_log():
    frame = from_simulation(simulate(SCENARIOS["bad_deploy"], seed=1))
    df, dropped = frame.for_discovery(log_skewed=False)
    assert set(dropped) == {"traffic_spike", "config_push"}  # never fire
    assert df["cpu_util"].mean() == pytest.approx(0, abs=1e-9)
    assert df["cpu_util"].std(ddof=0) == pytest.approx(1)
    assert set(df["deploy"].unique()) == {0.0, 1.0}  # events keep their scale
    logged, _ = frame.for_discovery(log_skewed=True)
    raw_skew = frame.data["gc_pause_ms"].skew()
    assert raw_skew > 2
    assert abs(logged["gc_pause_ms"].skew()) < raw_skew
    np.testing.assert_allclose(logged["traffic_rps"], df["traffic_rps"])  # not skewed
