import re

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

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
    )  # Check if all utc are 30 minutes apart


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


def test_validate():
    # Test missing column validation
    test_df = pd.DataFrame(
        {
            "SETTLEMENT_DATE": [""],
            "SETTLEMENT_PERIOD": [0],
            "ND": [0],
            "TSD": [0],
            "ts_utc": [""],
        }
    )
    with pytest.raises(
        dm.DataValidationError, match="The required columns are not present"
    ):
        assert dm.validate(test_df)
    # Test Out-Of-Range Period
    test_df = pd.DataFrame(
        {
            "SETTLEMENT_DATE": [""],
            "SETTLEMENT_PERIOD": [99],
            "ND": [0],
            "TSD": [0],
            "ts_utc": [""],
            "ts_local": [""],
        }
    )
    with pytest.raises(
        dm.DataValidationError,
        match="The DataFrame contains a Period outside of the expected range of 1-50",
    ):
        assert dm.validate(test_df)
    # Test Out-Of-Range Period
    test_df = pd.DataFrame(
        {
            "SETTLEMENT_DATE": ["2024-01-01", "2024-01-01", "2024-01-01"],
            "SETTLEMENT_PERIOD": [1, 1, 2],
            "ND": [0, 0, 0],
            "TSD": [0, 0, 0],
            "ts_utc": ["", "", ""],
            "ts_local": ["", "", ""],
        }
    )
    with pytest.raises(
        dm.DataValidationError,
        match=(re.escape("The DataFrame contains a duplicate (date, period) pairing")),
    ):
        assert dm.validate(test_df)
    # Test unexpected number of Periods
    test_df = pd.DataFrame(
        {
            "SETTLEMENT_DATE": ["2024-01-01", "2024-01-01", "2024-01-02"],
            "SETTLEMENT_PERIOD": [1, 2, 1],
            "ND": [0, 0, 0],
            "TSD": [0, 0, 0],
            "ts_utc": ["", "", ""],
            "ts_local": ["", "", ""],
        }
    )
    with pytest.raises(
        dm.DataValidationError,
        match=(
            "The DataFrame contains a local day that has an incorrect number of periods as its length implies"
        ),
    ):
        assert dm.validate(test_df)
    # Test if ND has any null or negative
    test_df = pd.DataFrame(
        columns=[
            "SETTLEMENT_DATE",
            "SETTLEMENT_PERIOD",
            "ND",
            "TSD",
            "ts_utc",
            "ts_local",
        ]
    )
    test_df["ts_local"] = pd.date_range(
        start="2024-01-01", end="2024-01-01", periods=48
    )
    test_df["SETTLEMENT_PERIOD"] = test_df.index + 1
    test_df["ND"] = None
    with pytest.raises(
        dm.DataValidationError,
        match=("The DataFrame contains an ND value which is either Null or Negative"),
    ):
        assert dm.validate(test_df)
    test_df["ND"] = -5
    with pytest.raises(
        dm.DataValidationError,
        match=("The DataFrame contains an ND value which is either Null or Negative"),
    ):
        assert dm.validate(test_df)
    # Test if valid df is returned and original df is immuted
    test_df["ND"] = 5
    expected_df = test_df.copy()
    result = dm.validate(test_df)
    assert_frame_equal(result, expected_df)
    assert_frame_equal(test_df, result)


def test_daily_summary():
    test_df = pd.DataFrame(
        columns=[
            "SETTLEMENT_DATE",
            "SETTLEMENT_PERIOD",
            "ND",
            "TSD",
            "ts_utc",
            "ts_local",
        ]
    )
    test_df["ts_local"] = pd.date_range(
        start="2024-01-01", end="2024-01-02", periods=48
    )
    test_df["ND"] = 20000
    result = dm.daily_summary(test_df)
    assert test_df["ND"].sum() * 0.5 == pytest.approx(result["nd_energy_mwh"].sum())
    assert len(test_df) == result["n_periods"].sum()
