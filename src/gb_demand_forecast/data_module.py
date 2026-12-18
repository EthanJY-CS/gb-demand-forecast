from datetime import datetime
from pathlib import Path

import pandas as pd


class DataValidationError(ValueError):
    pass


def load_raw(path: Path) -> pd.DataFrame:

    df = pd.read_csv(
        path, usecols=["SETTLEMENT_DATE", "SETTLEMENT_PERIOD", "ND", "TSD"], header=0
    )
    formats = ["%d-%b-%Y", "%Y-%m-%d"]
    date_str_example = df["SETTLEMENT_DATE"][0]
    for fmt in formats:
        try:
            datetime.strptime(date_str_example, fmt)
            df["SETTLEMENT_DATE"] = pd.to_datetime(df["SETTLEMENT_DATE"], format=fmt)
            return df  # Found a matching format
        except ValueError:
            continue  # Try next format

    # No format matched
    raise ValueError("No matching date format found")


def add_timestamps(df: pd.DataFrame) -> pd.DataFrame:
    period_length = 30
    timestamped_df = df.copy()
    timestamped_df["SETTLEMENT_DATE"] = timestamped_df[
        "SETTLEMENT_DATE"
    ].dt.tz_localize("Europe/London")
    timestamped_df["ts_utc"] = (
        timestamped_df["SETTLEMENT_DATE"]
        + pd.to_timedelta(
            (timestamped_df["SETTLEMENT_PERIOD"] - 1) * period_length, unit="m"
        )
    ).dt.tz_convert("UTC")
    timestamped_df["ts_local"] = timestamped_df["ts_utc"].dt.tz_convert("Europe/London")
    return timestamped_df


def validate(df: pd.DataFrame) -> pd.DataFrame:

    # Check if required columns are present
    required_cols = {
        "SETTLEMENT_DATE",
        "SETTLEMENT_PERIOD",
        "ND",
        "TSD",
        "ts_utc",
        "ts_local",
    }
    is_columns_missing = not required_cols.issubset(df.columns)
    if is_columns_missing:
        raise DataValidationError("The required columns are not present")

    # Check if ND has any Null or Negative values
    is_nd_null_or_neg = df.ND.isnull().any() or (df["ND"] < 0).any()
    if is_nd_null_or_neg:
        raise DataValidationError(
            "The DataFrame contains an ND value which is either Null or Negative"
        )

    # Check for duplicated utc or (date, period) pairings
    is_Date_Period_not_unique = (
        df.groupby(["SETTLEMENT_DATE", "SETTLEMENT_PERIOD"]).size().max() > 1
    )

    is_utc_not_unique = len(df["ts_utc"].unique()) != len(df["ts_utc"])
    if is_Date_Period_not_unique or is_utc_not_unique:
        raise DataValidationError(
            "The DataFrame contains a duplicate utc or (date, period) pairing"
        )

    # Check each local day has exactly the number of periods it's length implies (any period longer than 30 minutes implies missing data)
    deltas = df["ts_local"].diff()[1:]
    is_not_valid_day_consecutive = deltas[deltas > pd.Timedelta(minutes=30)].any()

    # Check each local day has exactly the number of periods it's length implies, includes min, max and expected

    day_length_df = df.copy()
    day_length_df["ts_local"] = day_length_df["ts_local"].dt.normalize()
    day_length_df = day_length_df.groupby("ts_local").agg(
        n_rows=("SETTLEMENT_PERIOD", "size"),
        min=("SETTLEMENT_PERIOD", "min"),
        max=("SETTLEMENT_PERIOD", "max"),
    )
    day_length_df = day_length_df.assign(
        expected_hours=(
            (day_length_df.index.tz_localize(None) + pd.Timedelta(days=1)).tz_localize(
                "Europe/London"
            )
            - day_length_df.index
        )
        / pd.Timedelta(hours=1)
    )
    day_length_df = day_length_df.assign(
        expected_periods=day_length_df["expected_hours"] * 2
    )
    day_length_df = day_length_df.assign(
        isexpected=(day_length_df["n_rows"] == day_length_df["expected_periods"])
    )
    day_length_df = day_length_df.assign(iswithinlowerrange=(day_length_df["min"] == 1))
    day_length_df = day_length_df.assign(
        iswithinhigherrange=(day_length_df["max"] == day_length_df["expected_periods"])
    )
    is_not_valid_day_length = (
        (not day_length_df["isexpected"].all())
        or (not day_length_df["iswithinlowerrange"].all())
        or (not day_length_df["iswithinhigherrange"].all())
    )
    if is_not_valid_day_consecutive or is_not_valid_day_length:
        raise DataValidationError(
            "The DataFrame contains a local day that has an incorrect number of periods as its length implies"
        )

    return df


def daily_summary(df: pd.DataFrame) -> pd.DataFrame:
    summary_df = df.copy()
    summary_df = summary_df.set_index("ts_local")
    summary_df = summary_df.resample("D").agg(
        n_periods=("ND", "size"),
        nd_mean_mw=("ND", "mean"),
        nd_peak_mw=("ND", "max"),
        nd_energy_mwh=("ND", "sum"),
    )
    period_length_hour = 0.5
    summary_df = summary_df.assign(
        nd_energy_mwh=summary_df["nd_energy_mwh"] * period_length_hour
    )
    summary_df["nd_peak_mw"] = summary_df["nd_peak_mw"].astype(
        "float64"
    )  # max returns an int (whole number), converting back to float keeps consistency
    return summary_df


def build_dataset(paths: list[Path]) -> pd.DataFrame:
    dataframe_list = []
    for path in paths:
        dataframe_list.append(load_raw(path))
    if dataframe_list == []:
        raise ValueError("No Files were found in data/raw")
    raw_dataset = pd.concat(dataframe_list, ignore_index=True)
    added_timestamps_dataset = add_timestamps(raw_dataset)
    validated_dataset = validate(added_timestamps_dataset)
    return validated_dataset


def find_raw_files(data_dir: Path) -> list[Path]:
    paths_list = [x for x in sorted(data_dir.glob("demanddata_*.csv"))]
    return paths_list
