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
    before = test_df.copy()
    timestamped_df = dm.add_timestamps(test_df)
    after = test_df
    assert_frame_equal(before, after)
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
    # Define one test_df to use for all validation tests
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
    test_df["SETTLEMENT_DATE"] = pd.date_range(
        start="2024-01-01", end="2024-01-03 23:30:00", periods=144
    )
    test_df["SETTLEMENT_PERIOD"] = test_df.index % 48 + 1
    test_df["ND"], test_df["TSD"] = 500, 500
    test_df["SETTLEMENT_DATE"] = pd.to_datetime(test_df["SETTLEMENT_DATE"].dt.date)
    test_df["SETTLEMENT_DATE"] = test_df["SETTLEMENT_DATE"].dt.tz_localize(
        "Europe/London"
    )
    test_df["ts_utc"] = (
        test_df["SETTLEMENT_DATE"]
        + pd.to_timedelta((test_df["SETTLEMENT_PERIOD"] - 1) * 30, unit="m")
    ).dt.tz_convert("UTC")
    test_df["ts_local"] = test_df["ts_utc"].dt.tz_convert("Europe/London")

    # Test missing column validation
    test_1_df = test_df.copy()
    test_1_df = test_1_df.drop("TSD", axis=1)
    with pytest.raises(
        dm.DataValidationError, match="The required columns are not present"
    ):
        assert dm.validate(test_1_df)

    # Test Out-Of-Range Period
    test_2_df = test_df.copy()
    test_2_df["SETTLEMENT_PERIOD"] = test_2_df["SETTLEMENT_PERIOD"].replace(48, 99)
    with pytest.raises(
        dm.DataValidationError,
        match="The DataFrame contains a Period outside of the expected range of 1-50",
    ):
        assert dm.validate(test_2_df)

    # Test duplicate (date, period) pairing
    test_3_df = test_df.copy()
    test_3_df = pd.concat([test_3_df, test_3_df])
    with pytest.raises(
        dm.DataValidationError,
        match=(re.escape("The DataFrame contains a duplicate (date, period) pairing")),
    ):
        assert dm.validate(test_3_df)

    # Test unexpected number of Periods
    test_4_df = test_df.copy()
    new_row = pd.DataFrame(
        {
            "SETTLEMENT_DATE": [
                pd.to_datetime("2024-01-01 00:00:00").tz_localize("Europe/London")
            ],
            "SETTLEMENT_PERIOD": [49],
            "ND": [500],
            "TSD": [500],
            "ts_utc": [pd.to_datetime("2024-01-01 23:59:59").tz_localize("UTC")],
            "ts_local": [
                pd.to_datetime("2024-01-01 23:59:59").tz_localize("Europe/London")
            ],
        }
    )
    test_4_df = pd.concat([test_4_df, new_row])
    with pytest.raises(
        dm.DataValidationError,
        match=(
            "The DataFrame contains a local day that has an incorrect number of periods as its length implies"
        ),
    ):
        assert dm.validate(test_4_df)

    # Test if ND has any null or negative
    test_5_df = test_df.copy()
    test_5_df["ND"] = None
    with pytest.raises(
        dm.DataValidationError,
        match=("The DataFrame contains an ND value which is either Null or Negative"),
    ):
        assert dm.validate(test_5_df)
    test_5_df["ND"] = -5
    with pytest.raises(
        dm.DataValidationError,
        match=("The DataFrame contains an ND value which is either Null or Negative"),
    ):
        assert dm.validate(test_5_df)

    # Test if valid df is returned and original df is immuted
    test_6_df = test_df.copy()
    expected_df = test_df.copy()
    result = dm.validate(test_6_df)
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
    before = test_df.copy()
    result = dm.daily_summary(test_df)
    after = test_df
    assert_frame_equal(before, after)
    assert test_df["ND"].sum() * 0.5 == pytest.approx(result["nd_energy_mwh"].sum())
    assert len(test_df) == result["n_periods"].sum()


def test_load_raw(tmp_path):
    file_path = tmp_path / "demanddata_2024.txt"
    file_path.write_text(
        "SETTLEMENT_DATE,SETTLEMENT_PERIOD,ND,TSD\n01-Jan-2024,1,500.0,1500.0\n01-Jan-2024,2,700.0,2000.0"
    )
    assert file_path.exists()
    print(file_path.read_text())
    test_df = dm.load_raw(file_path)
    expected_df = pd.DataFrame(
        {
            "SETTLEMENT_DATE": ["2024-01-01", "2024-01-01"],
            "SETTLEMENT_PERIOD": [1, 2],
            "ND": [500.0, 700.0],
            "TSD": [1500.0, 2000.0],
        }
    )
    expected_df["SETTLEMENT_DATE"] = pd.to_datetime(expected_df["SETTLEMENT_DATE"])
    assert_frame_equal(test_df, expected_df)


def test_build_dataset(tmp_path):
    file_path = tmp_path / "demanddata_2024.txt"
    file_path.write_text(
        "SETTLEMENT_DATE,SETTLEMENT_PERIOD,ND,TSD\n01-Jan-2024,1,500,500\n01-Jan-2024,2,500,500\n01-Jan-2024,3,500,500"
        "\n01-Jan-2024,4,500,500\n01-Jan-2024,5,500,500\n01-Jan-2024,6,500,500\n01-Jan-2024,7,500,500\n01-Jan-2024,8,500,500"
        "\n01-Jan-2024,9,500,500\n01-Jan-2024,10,500,500\n01-Jan-2024,11,500,500\n01-Jan-2024,12,500,500\n01-Jan-2024,13,500,500"
        "\n01-Jan-2024,14,500,500\n01-Jan-2024,15,500,500\n01-Jan-2024,16,500,500\n01-Jan-2024,17,500,500\n01-Jan-2024,18,500,500"
        "\n01-Jan-2024,19,500,500\n01-Jan-2024,20,500,500\n01-Jan-2024,21,500,500\n01-Jan-2024,22,500,500\n01-Jan-2024,23,500,500"
        "\n01-Jan-2024,24,500,500\n01-Jan-2024,25,500,500\n01-Jan-2024,26,500,500\n01-Jan-2024,27,500,500\n01-Jan-2024,28,500,500"
        "\n01-Jan-2024,29,500,500\n01-Jan-2024,30,500,500\n01-Jan-2024,31,500,500\n01-Jan-2024,32,500,500\n01-Jan-2024,33,500,500"
        "\n01-Jan-2024,34,500,500\n01-Jan-2024,35,500,500\n01-Jan-2024,36,500,500\n01-Jan-2024,37,500,500\n01-Jan-2024,38,500,500"
        "\n01-Jan-2024,39,500,500\n01-Jan-2024,40,500,500\n01-Jan-2024,41,500,500\n01-Jan-2024,42,500,500\n01-Jan-2024,43,500,500"
        "\n01-Jan-2024,44,500,500\n01-Jan-2024,45,500,500\n01-Jan-2024,46,500,500\n01-Jan-2024,47,500,500\n01-Jan-2024,48,500,500"
    )
    assert file_path.exists()
    print(file_path.read_text())
    test_df = dm.build_dataset([file_path])
    expected_df = pd.DataFrame(
        columns=[
            "SETTLEMENT_DATE",
            "SETTLEMENT_PERIOD",
            "ND",
            "TSD",
            "ts_utc",
            "ts_local",
        ]
    )
    expected_df["SETTLEMENT_DATE"] = pd.date_range(
        start="2024-01-01", end="2024-01-01", periods=48, unit="us"
    )
    expected_df["SETTLEMENT_PERIOD"] = expected_df.index % 48 + 1
    expected_df["ND"], expected_df["TSD"] = 500, 500
    expected_df["SETTLEMENT_DATE"] = expected_df["SETTLEMENT_DATE"].dt.tz_localize(
        "Europe/London"
    )
    expected_df["ts_utc"] = (
        expected_df["SETTLEMENT_DATE"]
        + pd.to_timedelta((expected_df["SETTLEMENT_PERIOD"] - 1) * 30, unit="m")
    ).dt.tz_convert("UTC")
    expected_df["ts_local"] = expected_df["ts_utc"].dt.tz_convert("Europe/London")
    assert_frame_equal(test_df, expected_df)
