import os
import re
from pathlib import Path

import pandas as pd
import pytest
from dotenv import load_dotenv
from pandas.testing import assert_frame_equal

import gb_demand_forecast.data_module as dm


def _make_day(kind_of_day: str) -> pd.DataFrame:
    if kind_of_day == "spring":
        start_day = "2024-03-31 00:00:00"
        end_day = "2024-03-31 22:30:00"
        EXPECTED_PERIODS = 46
    elif kind_of_day == "autumn":
        start_day = "2024-10-27 00:00:00"
        end_day = "2024-10-28 00:30:00"
        EXPECTED_PERIODS = 50
    elif kind_of_day == "summer":
        start_day = "2024-08-12 23:00:00"
        end_day = "2024-08-13 22:30:00"
        EXPECTED_PERIODS = 48
    else:
        start_day = "2024-01-01 00:00:00"
        end_day = "2024-01-01 23:30:00"
        EXPECTED_PERIODS = 48
    CONST_ND = 20000
    CONST_TSD = 20000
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
        start=start_day, end=end_day, periods=EXPECTED_PERIODS
    )
    test_df["SETTLEMENT_PERIOD"] = test_df.index % 48 + 1
    test_df["ND"], test_df["TSD"] = CONST_ND, CONST_TSD
    test_df["ts_utc"] = test_df["SETTLEMENT_DATE"].dt.tz_localize("UTC")
    test_df["ts_local"] = test_df["ts_utc"].dt.tz_convert("Europe/London")
    if kind_of_day == "autumn":
        test_df["SETTLEMENT_DATE"] = pd.to_datetime(end_day).date()
    else:
        test_df["SETTLEMENT_DATE"] = pd.to_datetime(start_day).date()
    return test_df


def test_normal_day():
    test_df = _make_day("normal")
    before = test_df.copy()
    after = test_df
    assert_frame_equal(before, after)
    normal_day_periods = 48
    assert len(test_df.SETTLEMENT_PERIOD) == normal_day_periods
    assert test_df[test_df["SETTLEMENT_PERIOD"] == 1].ts_local[0] == pd.to_datetime(
        "2024-01-01 00:00:00"
    ).tz_localize("Europe/London")  # Check if period 1 is aligned to 00:00:00 local


def test_spring_change():
    spring_day_periods = 46
    test_df = _make_day("spring")
    assert (
        len(test_df.SETTLEMENT_PERIOD) == spring_day_periods
    )  # Check if 46 periods long
    assert len(test_df["ts_utc"].unique()) == len(
        test_df["ts_utc"]
    )  # Check if all timestamps are unique
    period_length = 30.0
    deltas = test_df["ts_utc"].diff()[1:]
    is_not_valid_day = deltas[deltas > pd.Timedelta(minutes=period_length)].any()
    assert is_not_valid_day == False  # Check if all utc are 30 minutes apart


def test_autumn_change():
    autumn_day_periods = 50
    test_df = _make_day("autumn")
    assert (
        len(test_df.SETTLEMENT_PERIOD) == autumn_day_periods
    )  # Check if 50 periods long
    assert len(test_df["ts_utc"].unique()) == len(
        test_df["ts_utc"]
    )  # Check if all timestamps are unique


def test_summer_offset():
    test_df = _make_day("summer")
    assert test_df[test_df["SETTLEMENT_PERIOD"] == 1].ts_utc[0] == pd.to_datetime(
        "2024-08-12 23:00:00"
    ).tz_localize(
        "UTC"
    )  # Check if period 1 is aligned to 23:00:00 UTC the previous day


def test_validate_missing_column():
    # Test missing column validation
    test_df = _make_day("normal")
    test_df = test_df.drop("ND", axis=1)
    with pytest.raises(
        dm.DataValidationError, match="The required columns are not present"
    ):
        assert dm.validate(test_df)


def test_validate_period_oor():
    # Test Out-Of-Range Period
    test_df = _make_day("normal")
    test_df["SETTLEMENT_PERIOD"] = test_df["SETTLEMENT_PERIOD"].replace(48, 99)
    with pytest.raises(
        dm.DataValidationError,
        match="The DataFrame contains a Period outside of the expected range of 1-50",
    ):
        assert dm.validate(test_df)


def test_validate_duplicate():
    # Test duplicate (date, period) pairing
    test_df = _make_day("normal")
    test_df = pd.concat([test_df, test_df])
    with pytest.raises(
        dm.DataValidationError,
        match=(re.escape("The DataFrame contains a duplicate (date, period) pairing")),
    ):
        assert dm.validate(test_df)


def test_validate_unexpected_period_length():
    # Test unexpected number of Periods
    test_df = _make_day("normal")
    test_df = test_df.drop(5)
    with pytest.raises(
        dm.DataValidationError,
        match=(
            "The DataFrame contains a local day that has an incorrect number of periods as its length implies"
        ),
    ):
        assert dm.validate(test_df)


def test_validate_ND_NullOrNeg():
    # Test if ND has any null or negative
    test_df = _make_day("normal")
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


def test_validate_df_valid_and_immutable():
    # Test if valid df is returned and original df is immuted
    test_df = _make_day("normal")
    expected_df = test_df.copy()
    result = dm.validate(test_df)
    assert_frame_equal(result, expected_df)
    assert_frame_equal(test_df, result)


def test_daily_summary():
    test_df = _make_day("normal")
    before = test_df.copy()
    result = dm.daily_summary(test_df)
    after = test_df
    assert_frame_equal(before, after)
    period_length_hour = 0.5
    assert test_df["ND"].sum() * period_length_hour == pytest.approx(
        result["nd_energy_mwh"].sum()
    )
    assert len(test_df) == result["n_periods"].sum()


def test_daily_summary_short_day():
    expected_nd_mean = 20000.0
    # Example short day
    test_df = _make_day("spring")
    result = dm.daily_summary(test_df)
    expected_periods = 46
    short_day = pd.DataFrame(result[result["n_periods"] == expected_periods])
    assert short_day["nd_mean_mw"].mean() == expected_nd_mean


def test_daily_summary_long_day():
    expected_nd_mean = 20000.0
    # Example long day
    # Using grouper by freq = 'D' means 2 days from the 50 local ts shift into the next day summary correctly
    # i.e. 2 rows of daily summary of which, n_periods values = [48, 2]
    test_df = _make_day("autumn")
    result = dm.daily_summary(test_df)
    expected_periods = [48, 2]
    long_day = pd.DataFrame(result[result["n_periods"].isin(expected_periods)])
    assert long_day["nd_mean_mw"].mean() == expected_nd_mean


def test_load_raw(tmp_path):
    file_path = tmp_path / "demanddata_2024.csv"
    file_path.write_text(
        "SETTLEMENT_DATE,SETTLEMENT_PERIOD,ND,TSD\n01-Jan-2024,1,500.0,1500.0\n01-Jan-2024,2,700.0,2000.0"
    )
    assert file_path.exists()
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
    file_path = tmp_path / "demanddata_2024.csv"
    test_df = _make_day("normal")
    test_df.to_csv(file_path, index=False)
    assert file_path.exists()
    test_df = dm.build_dataset([file_path])
    expected_df = _make_day("normal")
    assert_frame_equal(test_df, expected_df)

    # Check if no files were passed into build_dataset
    with pytest.raises(
        ValueError,
        match=("No Files were found in data/raw"),
    ):
        assert dm.build_dataset([])

    # Check for no overlap in files (duplicates or missing periods) these checks are in validate already
    assert_frame_equal(test_df, dm.validate(test_df))


def test_find_raw_files_sorted_and_only_demand_data_returned():
    load_dotenv()
    expected_files = [
        Path(os.getenv("ROOT_DIR") + os.getenv("DATA_DIR") + "/demanddata_2024.csv"),
        Path(os.getenv("ROOT_DIR") + os.getenv("DATA_DIR") + "/demanddata_2025.csv"),
    ]
    p = Path(os.getenv("ROOT_DIR") + os.getenv("DATA_DIR"))
    found_files = dm.find_raw_files(p)
    assert expected_files == found_files
