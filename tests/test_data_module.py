import pandas as pd

import gb_demand_forecast.data_module as dm


def test_normal_day():
    test_df = pd.DataFrame()
    test_df["SETTLEMENT_DATE"] = pd.date_range(
        start="2024-01-01", end="2024-01-01", periods=48
    )
    test_df["SETTLEMENT_PERIOD"] = test_df.index + 1
    timestamped_df = dm.add_timestamps(test_df)
    assert timestamped_df["SETTLEMENT_PERIOD"].max() == len(
        timestamped_df["SETTLEMENT_PERIOD"]
    )  # Check if 48 periods long
    assert timestamped_df[timestamped_df["SETTLEMENT_PERIOD"] == 1].ts_local[
        0
    ] == pd.to_datetime("2024-01-01 00:00:00").tz_localize(
        "Europe/London"
    )  # Check if period 1 is aligned to 00:00:00 local


def test_spring_change():
    test_df = pd.DataFrame()
    test_df["SETTLEMENT_DATE"] = pd.date_range(
        start="2024-03-31", end="2024-03-31", periods=46
    )
    test_df["SETTLEMENT_PERIOD"] = test_df.index + 1
    timestamped_df = dm.add_timestamps(test_df)
    period_length = 30.0
    timestamped_df["minutes_diff"] = (
        timestamped_df["ts_utc"].diff().dt.total_seconds() / 60
    )
    timestamped_df["minutes_diff"] = timestamped_df["minutes_diff"].fillna(
        period_length
    )
    assert timestamped_df["SETTLEMENT_PERIOD"].max() == len(
        timestamped_df["SETTLEMENT_PERIOD"]
    )  # Check if 46 periods long
    assert len(timestamped_df["ts_utc"].unique()) == len(
        timestamped_df["ts_utc"]
    )  # Check if all timestamps are unique
    assert (
        timestamped_df["minutes_diff"].mean() == period_length
    )  # Check if all utc are 30 minutes apart - If conisitant Max AND Min should be the same regardless, just like saying mean == 0.5


def test_autumn_change():
    test_df = pd.DataFrame()
    test_df["SETTLEMENT_DATE"] = pd.date_range(
        start="2024-10-27", end="2024-10-27", periods=50
    )
    test_df["SETTLEMENT_PERIOD"] = test_df.index + 1
    timestamped_df = dm.add_timestamps(test_df)
    assert timestamped_df["SETTLEMENT_PERIOD"].max() == len(
        timestamped_df["SETTLEMENT_PERIOD"]
    )  # Check if 50 periods long
    assert len(timestamped_df["ts_utc"].unique()) == len(
        timestamped_df["ts_utc"]
    )  # Check if all timestamps are unique


def test_summer_offset():
    test_df = pd.DataFrame()
    test_df["SETTLEMENT_DATE"] = pd.date_range(
        start="2024-08-13", end="2024-08-13", periods=48
    )
    test_df["SETTLEMENT_PERIOD"] = test_df.index + 1
    timestamped_df = dm.add_timestamps(test_df)
    assert timestamped_df[timestamped_df["SETTLEMENT_PERIOD"] == 1].ts_utc[
        0
    ] == pd.to_datetime("2024-08-12 23:00:00").tz_localize(
        "UTC"
    )  # Check if period 1 is aligned to 23:00:00 UTC the previous day
