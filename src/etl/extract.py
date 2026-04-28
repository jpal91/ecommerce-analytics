"""Extract: load raw CSVs and profile their contents."""

import re
from pathlib import Path

import pandas as pd

from src.config import DATA_RAW


def _to_snake_case(name: str) -> str:
    """Convert a column name to snake_case.

    Handles camelCase, PascalCase, spaces, and dashes.

    >>> _to_snake_case("orderId")
    'order_id'
    >>> _to_snake_case("Customer Name")
    'customer_name'
    """
    # Insert underscore between lowercase→uppercase transitions
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    # Replace spaces/hyphens with underscores
    name = re.sub(r"[\s\-]+", "_", name)
    # Collapse multiple underscores
    name = re.sub(r"_+", "_", name)
    return name.strip("_").lower()


def scan_raw_directory() -> dict[str, Path]:
    """Find all CSV files in DATA_RAW.

    Returns:
        dict mapping table name (stem) → file path.
    """
    csv_files = sorted(DATA_RAW.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {DATA_RAW}")

    return {path.stem: path for path in csv_files}


def read_csv(path: Path) -> pd.DataFrame:
    """Read a CSV file into a DataFrame."""
    return pd.read_csv(path)


def profile_dataframe(df: pd.DataFrame, name: str) -> pd.DataFrame:
    """Generate a profiling summary for a DataFrame.

    Returns a DataFrame with columns:
        table, column, dtype, row_count, null_count, null_pct, unique_count
    """
    rows: list[dict] = []
    total = len(df)

    for col in df.columns:
        null_count = int(df[col].isna().sum())
        rows.append(
            {
                "table": name,
                "column": col,
                "dtype": str(df[col].dtype),
                "row_count": total,
                "null_count": null_count,
                "null_pct": round(null_count / total * 100, 2) if total else 0,
                "unique_count": int(df[col].nunique()),
            }
        )
    return pd.DataFrame(rows)


def extract() -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Run the full extraction phase.

    1. Scan DATA_RAW for CSVs
    2. Read each one into a DataFrame
    3. Standardize column names to snake_case
    4. Profile each table

    Returns:
        (dataframes, profile_report)
    """
    file_map = scan_raw_directory()
    dataframes: dict[str, pd.DataFrame] = {}
    profiles: list[pd.DataFrame] = []

    for table_name, path in file_map.items():
        df = read_csv(path)
        df.columns = [_to_snake_case(c) for c in df.columns]
        dataframes[table_name] = df
        profiles.append(profile_dataframe(df, table_name))

    profile_report = pd.concat(profiles, ignore_index=True)
    return dataframes, profile_report


if __name__ == "__main__":
    dfs, report = extract()

    print("=" * 72)
    print("EXTRACTION COMPLETE")
    print("=" * 72)
    print(f"\nLoaded {len(dfs)} tables:\n")
    for name, df in dfs.items():
        print(f"  {name:<45} {len(df):>8,} rows  |  {len(df.columns):>3} columns")
    print(f"\n{report.to_string(index=False)}")
