"""Print a small hexadecimal preview of database pages for learning."""
import sys
from pathlib import Path
from testudo.storage.disk_manager import PAGE_SIZE

path = Path(sys.argv[1] if len(sys.argv) > 1 else "company_data/data.db")
with path.open("rb") as f:
    header = f.read(PAGE_SIZE)
    print(f"file={path} header={header[:16].hex(' ')}")
    pid = 0
    while True:
        page = f.read(PAGE_SIZE)
        if not page:
            break
        print(f"page {pid}: {page[:64].hex(' ')}")
        pid += 1
