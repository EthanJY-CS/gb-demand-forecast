import re
from pathlib import Path

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

import gb_demand_forecast.data_module as dm


def _make_day(kind_of_day: str) -> pd.DataFrame:
    if kind_of_day == "spring":
        start_day = end_day = "2024-03-31"
        EXPECTED_PERIODS = 46
    elif kind_of_day == "autumn":
        start_day = end_day = "2024-10-27"
        EXPECTED_PERIODS = 50
    elif kind_of_day == "summer":
        start_day = end_day = "2024-08-13"
        EXPECTED_PERIODS = 48
    elif kind_of_day == "last_day_of_year":
        start_day = end_day = "2023-12-31"
        EXPECTED_PERIODS = 48
    elif kind_of_day == "multi_day":
        start_day = "2024-01-01"
        end_day = "2024-01-03 23:30:00"
        EXPECTED_PERIODS = 144
    else:
        start_day = end_day = "2024-01-01"
        EXPECTED_PERIODS = 48
    CONST_ND = 20000
    CONST_TSD = 20000
    test_df = pd.DataFrame(
        columns=[
            "SETTLEMENT_DATE",
            "SETTLEMENT_PERIOD",
            "ND",
            "TSD",
        ]
    )
    test_df["SETTLEMENT_DATE"] = pd.date_range(
        start=start_day, end=end_day, periods=EXPECTED_PERIODS
    ).normalize()
    if EXPECTED_PERIODS == 46 or EXPECTED_PERIODS == 50:
        test_df["SETTLEMENT_PERIOD"] = test_df.index % EXPECTED_PERIODS + 1
    else:
        test_df["SETTLEMENT_PERIOD"] = test_df.index % 48 + 1
    test_df["ND"], test_df["TSD"] = CONST_ND, CONST_TSD
    test_df = dm.add_timestamps(test_df)
    return test_df


def test_normal_day():
    test_df = _make_day("normal")
    normal_day_periods = 48
    assert len(test_df.SETTLEMENT_PERIOD) == normal_day_periods
    assert test_df.ts_local[0] == pd.to_datetime("2024-01-01 00:00:00").tz_localize(
        "Europe/London"
    )  # Check if period 1 is aligned to 00:00:00 local


def test_spring_change():
    test_df = _make_day("spring")
    test_df = dm.validate(test_df)
    assert len(test_df["ts_utc"].unique()) == len(
        test_df["ts_utc"]
    )  # Check if all timestamps are unique
    period_length = 30.0
    deltas = test_df["ts_utc"].diff()[1:]
    is_not_valid_day = deltas[deltas > pd.Timedelta(minutes=period_length)].any()
    assert is_not_valid_day == False  # Check if all utc are 30 minutes apart
    assert test_df.ts_local[2] == pd.to_datetime("2024-03-31 02:00:00").tz_localize(
        "Europe/London"
    )
    test_df.iloc[-1, 1] = 48
    with pytest.raises(
        dm.DataValidationError,
        match="The DataFrame contains a local day that has an incorrect number of periods as its length implies",
    ):
        assert dm.validate(test_df)


def test_spring_change_of_wrong_length():
    test_df = _make_day("spring")
    test_df.iloc[-1, 1] = 48
    with pytest.raises(
        dm.DataValidationError,
        match="The DataFrame contains a local day that has an incorrect number of periods as its length implies",
    ):
        assert dm.validate(test_df)


def test_autumn_change():
    test_df = _make_day("autumn")
    test_df = dm.validate(test_df)
    assert len(test_df["ts_utc"].unique()) == len(
        test_df["ts_utc"]
    )  # Check if all timestamps are unique
    assert test_df.ts_local[3] == pd.to_datetime("2024-10-27 01:30:00").tz_localize(
        "Europe/London", ambiguous=True
    )
    assert test_df.ts_local[4] == pd.to_datetime("2024-10-27 01:00:00").tz_localize(
        "Europe/London", ambiguous=False
    )


def test_autumn_change_of_wrong_length():
    test_df = _make_day("autumn")
    test_df = test_df[:-2]
    with pytest.raises(
        dm.DataValidationError,
        match="The DataFrame contains a local day that has an incorrect number of periods as its length implies",
    ):
        assert dm.validate(test_df)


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
    # Test Out-Of-Range Period for normal day with a period of 50
    test_df = _make_day("normal")
    test_df["SETTLEMENT_PERIOD"] = test_df["SETTLEMENT_PERIOD"].replace(48, 50)
    with pytest.raises(
        dm.DataValidationError,
        match="The DataFrame contains a local day that has an incorrect number of periods as its length implies",
    ):
        assert dm.validate(test_df)


def test_validate_unique_utc():
    # Test utc unique
    test_df = _make_day("normal")
    test_df.iloc[1, 4] = pd.NaT
    test_df["ts_utc"] = test_df["ts_utc"].ffill()
    with pytest.raises(
        dm.DataValidationError,
        match=(
            re.escape(
                "The DataFrame contains a duplicate utc or (date, period) pairing"
            )
        ),
    ):
        assert dm.validate(test_df)


def test_validate_duplicate():
    # Test duplicate (date, period) pairing
    test_df = _make_day("normal")
    test_df = pd.concat([test_df, test_df])
    with pytest.raises(
        dm.DataValidationError,
        match=(
            re.escape(
                "The DataFrame contains a duplicate utc or (date, period) pairing"
            )
        ),
    ):
        assert dm.validate(test_df)


def test_validate_unexpected_period_length():
    # Test unexpected number of Periods for normal day = 46
    test_df = _make_day("normal")
    test_df = test_df[:-2]
    with pytest.raises(
        dm.DataValidationError,
        match=(
            "The DataFrame contains a local day that has an incorrect number of periods as its length implies"
        ),
    ):
        assert dm.validate(test_df)


def test_validate_missing_middle_day():
    # Test missing middle day (2024-01-02 removed)
    test_df = _make_day("multi_day")
    test_df = test_df.drop(test_df.index[48:96])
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
    assert_frame_equal(
        before, test_df
    )  # Check to see if original has been mutated or not by the function.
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
    test_df = _make_day("autumn")
    result = dm.daily_summary(test_df)
    expected_periods = 50
    long_day = pd.DataFrame(result[result["n_periods"] == expected_periods])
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


def test_load_raw_no_date_format_found(tmp_path):
    # Date format to test = %d-%m-%Y
    file_path = tmp_path / "demanddata_2024.csv"
    file_path.write_text(
        "SETTLEMENT_DATE,SETTLEMENT_PERIOD,ND,TSD\n01-01-2024,1,500.0,1500.0\n01-01-2024,2,700.0,2000.0"
    )
    with pytest.raises(
        ValueError,
        match=("No matching date format found"),
    ):
        assert dm.load_raw(file_path)


def test_build_dataset(tmp_path):
    file_path = tmp_path / "demanddata_2024.csv"
    test_df = _make_day("normal")
    test_df["SETTLEMENT_DATE"] = test_df["SETTLEMENT_DATE"].dt.date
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


def test_build_dataset_overlapping_files(tmp_path):
    file_path_1 = tmp_path / "demanddata_2023.csv"
    file_path_2 = tmp_path / "demanddata_2024.csv"
    test_df_year_1 = pd.concat([_make_day("last_day_of_year"), _make_day("normal")])
    test_df_year_2 = _make_day("normal")
    test_df_year_1["SETTLEMENT_DATE"] = test_df_year_1["SETTLEMENT_DATE"].dt.date
    test_df_year_1.to_csv(file_path_1, index=False)
    test_df_year_2["SETTLEMENT_DATE"] = test_df_year_2["SETTLEMENT_DATE"].dt.date
    test_df_year_2.to_csv(file_path_2, index=False)
    # Overlapping-files will be picked up by validate, which will catch duplicate utc or date/period pairs
    with pytest.raises(
        dm.DataValidationError,
        match=(
            re.escape(
                "The DataFrame contains a duplicate utc or (date, period) pairing"
            )
        ),
    ):
        assert dm.build_dataset([file_path_1, file_path_2])


def test_build_dataset_two_date_format_case(tmp_path):
    file_path_1 = tmp_path / "demanddata_2023.csv"
    file_path_2 = tmp_path / "demanddata_2024.csv"
    test_df_year_1 = _make_day("last_day_of_year")
    test_df_year_1["SETTLEMENT_DATE"] = test_df_year_1["SETTLEMENT_DATE"].dt.strftime(
        "%d-%b-%Y"
    )
    test_df_year_2 = _make_day("normal")
    test_df_year_1.to_csv(file_path_1, index=False)
    test_df_year_2["SETTLEMENT_DATE"] = test_df_year_2["SETTLEMENT_DATE"].dt.date
    test_df_year_2.to_csv(file_path_2, index=False)
    full_dataset = dm.build_dataset([file_path_1, file_path_2])
    assert full_dataset["SETTLEMENT_DATE"][0] == pd.to_datetime(
        "2023-12-31"
    ).tz_localize(
        "Europe/London"
    )  # Check first row (1st file) is of expected datetime format
    assert full_dataset["SETTLEMENT_DATE"][len(full_dataset) - 1] == pd.to_datetime(
        "2024-01-01"
    ).tz_localize(
        "Europe/London"
    )  # Check last row (2nd file) is of expected datetime format
    # Check if index is unqiue after build_dataset
    assert full_dataset.index.nunique() == len(full_dataset)


def test_find_raw_files_sorted_and_only_demand_data_returned(tmp_path):
    test_file_1 = tmp_path / "demanddata_2025.csv"
    test_file_2 = tmp_path / "demanddata_2024.csv"
    test_file_3 = tmp_path / "yippie.csv"
    test_file_1.write_text(
        "SETTLEMENT_DATE,SETTLEMENT_PERIOD,ND,TSD\n01-Jan-2025,1,500.0,1500.0\n01-Jan-2025,2,700.0,2000.0"
    )
    test_file_2.write_text(
        "SETTLEMENT_DATE,SETTLEMENT_PERIOD,ND,TSD\n01-Jan-2024,1,500.0,1500.0\n01-Jan-2024,2,700.0,2000.0"
    )
    test_file_3.write_text("test, 1")

    # Check to see if only matched files are returned and in order
    expected_files = [
        Path(test_file_2),
        Path(test_file_1),
    ]
    p = Path(tmp_path)
    found_files = dm.find_raw_files(p)
    assert expected_files == found_files
