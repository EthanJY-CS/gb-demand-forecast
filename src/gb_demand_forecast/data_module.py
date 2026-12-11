from pathlib import Path

import pandas as pd


class DataValidationError(ValueError):
    def __init__(self, message):
        super().__init__(self, message)
        self.message = message

    def __str__(self):
        return self.message


def load_raw(path: Path) -> pd.DataFrame:
    if "2024" in str(path):
        date_format = "%d-%b-%Y"
    elif "2025" in str(path):
        date_format = "%Y-%m-%d"
    else:
        date_format = "mixed"
    df = pd.read_csv(
        path, usecols=["SETTLEMENT_DATE", "SETTLEMENT_PERIOD", "ND", "TSD"]
    )
    df["SETTLEMENT_DATE"] = pd.to_datetime(
        df["SETTLEMENT_DATE"], format=date_format, errors="raise"
    )
    return df


def add_timestamps(df: pd.DataFrame) -> pd.DataFrame:
    timestamped_df = df.copy()
    timestamped_df["SETTLEMENT_DATE"] = timestamped_df[
        "SETTLEMENT_DATE"
    ].dt.tz_localize("Europe/London")
    timestamped_df["ts_utc"] = (
        timestamped_df["SETTLEMENT_DATE"]
        + pd.to_timedelta((timestamped_df["SETTLEMENT_PERIOD"] - 1) * 30, unit="m")
    ).dt.tz_convert("UTC")
    timestamped_df["ts_local"] = timestamped_df["ts_utc"].dt.tz_convert("Europe/London")
    return timestamped_df


def validate(df: pd.DataFrame) -> pd.DataFrame:
    valid_df = df.copy()

    # Check if required columns are present
    required_cols = {
        "SETTLEMENT_DATE",
        "SETTLEMENT_PERIOD",
        "ND",
        "TSD",
        "ts_utc",
        "ts_local",
    }
    is_columns_missing = not required_cols.issubset(valid_df.columns)

    # Check if period is outside of expected range using min/max outside of 1-50
    is_period_outside_of_range = (
        valid_df["SETTLEMENT_PERIOD"].min() < 1
        or valid_df["SETTLEMENT_PERIOD"].max() > 50
    )

    # Check for duplicated (date, period) pairings
    is_Date_Period_not_unique = (
        valid_df.groupby(["SETTLEMENT_DATE", "SETTLEMENT_PERIOD"]).size().max() > 1
    )

    # Check each local day has exactly the number of periods it's length implies
    expected_periods = {46, 48, 50}
    period_counts = valid_df.groupby(pd.Grouper(key="ts_local", freq="D")).size()
    is_not_valid_day = not period_counts.isin(expected_periods).all()

    # Check if ND has any Null or Negative values
    is_nd_null_or_neg = valid_df.ND.isnull().any() or (valid_df["ND"] < 0).any()

    if is_columns_missing:
        raise DataValidationError("The required columns are not present")
    elif is_period_outside_of_range:
        raise DataValidationError(
            "The DataFrame contains a Period outside of the expected range of 1-50"
        )
    elif is_Date_Period_not_unique:
        raise DataValidationError(
            "The DataFrame contains a duplicate (date, period) pairing"
        )
    elif is_not_valid_day:
        raise DataValidationError(
            "The DataFrame contains a local day that has an incorrect number of periods as its length implies"
        )
    elif is_nd_null_or_neg:
        raise DataValidationError(
            "The DataFrame contains an ND value which is either Null or Negative"
        )
    else:
        return valid_df


def daily_summary(df: pd.DataFrame) -> pd.DataFrame:
    summary_df = df.copy()
    summary_df = summary_df.groupby(pd.Grouper(key="ts_local", freq="D")).agg(
        n_periods=("ND", "size"),
        nd_mean_mw=("ND", "mean"),
        nd_peak_mw=("ND", "max"),
        nd_energy_mwh=("ND", "sum"),
    )
    summary_df = summary_df.assign(nd_energy_mwh=summary_df["nd_energy_mwh"] * 0.5)
    summary_df["nd_peak_mw"] = summary_df["nd_peak_mw"].astype(
        "float64"
    )  # max returns an int (whole number), converting back to float keeps consistency
    return summary_df


def build_dataset(paths: list[Path]) -> pd.DataFrame:
    dataframe_list = []
    for path in paths:
        dataframe_list.append(load_raw(path))
    raw_dataset = pd.concat(dataframe_list)
    added_timestamps_dataset = add_timestamps(raw_dataset)
    validated_dataset = validate(added_timestamps_dataset)
    return validated_dataset


def find_raw_files(data_dir: Path) -> list[Path]:
    paths_list = [x for x in sorted(data_dir.glob("demanddata_*.csv"))]
    return paths_list
