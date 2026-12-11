"""Run a small end-to-end Testudo example without installing the package."""
from pathlib import Path
import sys
import tempfile

# Make `python examples/quickstart.py` work from the project root (and elsewhere).
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from testudo import Database  # noqa: E402


def main() -> None:
    # A fresh temporary database makes the example repeatable on every run.
    with tempfile.TemporaryDirectory(prefix="testudo-quickstart-") as data_dir:
        with Database(data_dir) as db:
            db.create_table(
                "users",
                {"id": "int", "name": "str", "email": "str", "age": "int"},
                primary_key="id",
            )
            db.insert("users", {
                "id": 1,
                "name": "Tushar",
                "email": "tushar@example.com",
                "age": 22,
            })
            db.insert("users", {
                "id": 2,
                "name": "Aarav",
                "email": "aarav@example.com",
                "age": 23,
            })

            print("Before index:", db.explain("users", {"email": "tushar@example.com"}))
            db.create_index("users", "email", unique=True)
            print("After index: ", db.explain("users", {"email": "tushar@example.com"}))
            print("Query result:", db.select("users", {"email": "tushar@example.com"}))
            print("Buffer pool:", db.pool.stats())


if __name__ == "__main__":
    main()
