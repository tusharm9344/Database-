"""Small correctness-checked demonstration of table scan vs index scan."""
from pathlib import Path
import statistics
import sys
import tempfile
import time

# Make `python benchmarks/scan_vs_index.py` work without `pip install -e .`.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from testudo import Database  # noqa: E402


def measure_query(db: Database, repeats: int = 7) -> tuple[float, list[dict]]:
    """Return median elapsed seconds and the final result set."""
    samples = []
    result = []
    for _ in range(repeats):
        start = time.perf_counter()
        result = db.select("items", {"tag": "tag-42"})
        samples.append(time.perf_counter() - start)
    return statistics.median(samples), result


def main() -> None:
    row_count = 100
    with tempfile.TemporaryDirectory(prefix="testudo-benchmark-") as data_dir:
        with Database(data_dir, buffer_capacity=128) as db:
            db.create_table("items", {"id": "int", "tag": "str"}, primary_key="id")
            for i in range(row_count):
                db.insert("items", {"id": i, "tag": f"tag-{i % 100}"})

            scan_plan = db.explain("items", {"tag": "tag-42"})
            scan_seconds, scan_rows = measure_query(db)

            db.create_index("items", "tag")
            index_plan = db.explain("items", {"tag": "tag-42"})
            index_seconds, index_rows = measure_query(db)

            # Do not report a timing comparison if the two paths returned different rows.
            assert scan_rows == index_rows, "table scan and index scan returned different results"
            assert len(index_rows) == row_count // 100

            print(f"Rows loaded: {row_count}")
            print(f"Rows matching tag-42: {len(index_rows)}")
            print(f"Before index plan: {scan_plan}")
            print(f"After index plan:  {index_plan}")
            print(f"Table scan median ({7} runs): {scan_seconds:.6f} seconds")
            print(f"Index scan median ({7} runs): {index_seconds:.6f} seconds")
            if index_seconds > 0:
                print(f"Observed speed ratio: {scan_seconds / index_seconds:.2f}x")
            print(f"Buffer pool stats: {db.pool.stats()}")
            print("Note: this is a small demonstration, not a rigorous benchmark.")


if __name__ == "__main__":
    main()
