import pandas as pd


def load_raw(path, date_format: str) -> pd.DataFrame:
    df = pd.read_csv(
        path, usecols=["SETTLEMENT_DATE", "SETTLEMENT_PERIOD", "ND", "TSD"]
    )
    df["SETTLEMENT_DATE"] = pd.to_datetime(
        df["SETTLEMENT_DATE"], format=date_format, errors="raise"
    )
    return df


def add_timestamps(df: pd.DataFrame) -> pd.DataFrame:
    new_df = df.copy()
    new_df["SETTLEMENT_DATE"] = new_df["SETTLEMENT_DATE"].dt.tz_localize(
        "Europe/London"
    )
    new_df["ts_utc"] = (
        new_df["SETTLEMENT_DATE"]
        + pd.to_timedelta((new_df["SETTLEMENT_PERIOD"] - 1) * 30, unit="m")
    ).dt.tz_convert("UTC")
    new_df["ts_local"] = new_df["ts_utc"].dt.tz_convert("Europe/London")
    return new_df
