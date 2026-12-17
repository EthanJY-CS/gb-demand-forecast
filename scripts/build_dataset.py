import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

import gb_demand_forecast.data_module as dm

if __name__ == "__main__":
    load_dotenv()
    ROOT = Path(__file__).resolve().parents[1]
    p = ROOT / Path(os.getenv("DATA_DIR", "data/raw"))
    found_files = dm.find_raw_files(p)
    full_dataset = dm.build_dataset(found_files)
    print(f"Full Dataset contains {len(full_dataset)} rows")
    print(
        f"2024 Dataset contains {len(full_dataset[pd.to_datetime(full_dataset['SETTLEMENT_DATE']).dt.year == 2024])} rows"
    )
    print(
        f"2025 Dataset contains {len(full_dataset[pd.to_datetime(full_dataset['SETTLEMENT_DATE']).dt.year == 2025])} rows"
    )
    print()
    clock_change_days = full_dataset.groupby("SETTLEMENT_DATE")[
        "SETTLEMENT_PERIOD"
    ].agg(n_periods="max")
    clock_change_days = clock_change_days[clock_change_days["n_periods"] != 48]
    print("The Days that have 46 or 50 periods (Clock Change days) are:")
    print(clock_change_days)
    summary_dataset = dm.daily_summary(full_dataset)
    print()
    print(f"Full Summary Dataset contains {len(summary_dataset)} rows")
    print(
        f"Summary for 2024 Dataset contains {len(summary_dataset[summary_dataset.index.to_series().between('2024-01-01', '2024-12-31')])} rows"
    )
    print(
        f"Summary for 2025 Dataset contains {len(summary_dataset[summary_dataset.index.to_series().between('2025-01-01', '2025-12-31')])} rows"
    )
