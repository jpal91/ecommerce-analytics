"""Pipeline: run the full ETL process end-to-end."""

from src.config import DATABASE_PATH
from src.etl.extract import extract
from src.etl.load import load
from src.etl.transform import transform


def run() -> None:
    """Execute the full ETL pipeline: Extract → Transform → Load."""
    print("\n" + "=" * 72)
    print("PHASE 1: EXTRACT")
    print("=" * 72)
    raw, profile = extract()

    print("\n" + "=" * 72)
    print("PHASE 2: TRANSFORM")
    print("=" * 72)
    transformed = transform(raw)
    print("Transformed tables:")
    for name, df in transformed.items():
        print(f"  {name:<30} {len(df):>10,} rows  |  {len(df.columns):>2} columns")

    print("\n" + "=" * 72)
    print("PHASE 3: LOAD")
    print("=" * 72)
    engine = load(transformed)

    print(f"\nPipeline complete. Database ready at {DATABASE_PATH}")
    engine.dispose()


if __name__ == "__main__":
    run()
