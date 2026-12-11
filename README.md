# Testudo — Persistent Embedded Database Engine

Testudo is a compact educational database engine written in Python. It demonstrates the core ideas from Code With Sep's **Write a Database from Scratch** playlist: persistent indexes, B+ Trees, page-oriented storage, index management, caching, bitmap indexes, deletion/rebalancing, and query operations.

It is an embedded database (runs inside the Python process), not a SQL server or a production replacement for SQLite/PostgreSQL.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\\Scripts\\activate
pip install -e .
python examples/quickstart.py
```

```python
from testudo import Database

db = Database("company_data")
db.create_table("employees", {
    "id": "int", "name": "str", "department": "str", "salary": "int"
}, primary_key="id")

db.insert("employees", {"id": 1, "name": "Asha", "department": "Engineering", "salary": 90000})
db.create_index("employees", "salary")
db.create_bitmap_index("employees", "department")

rows = db.select(
    "employees",
    where={"salary": {"$gte": 50000}},
    order_by="salary", descending=True, offset=0, limit=10
)
print(rows)
print(db.explain("employees", {"salary": {"$gte": 50000}}))
db.close()
```

## Implemented features

- Fixed 4096-byte pages and a persistent database file.
- JSON record pages and B+ Tree node pages with a binary page envelope (`BTND` magic + payload length).
- Page-backed B+ Tree: lookup, insertion, leaf/internal splits, linked leaves, ordered iteration, deletion, sibling borrowing, merging and root shrinking.
- Primary and secondary B+ Tree indexes; unique and non-unique secondary indexes.
- Bitmap indexes for low-cardinality columns, including equality and bitmap set operations (AND/OR/NOT).
- Index manager facade for creating and retrieving index structures.
- LRU buffer pool, dirty-page flushing, statistics, and pin/unpin protection against eviction.
- Query filtering (`$eq`, `$ne`, `$gt`, `$gte`, `$lt`, `$lte`), AND within a condition dictionary, OR across a list of condition dictionaries, sorting, OFFSET and LIMIT.
- Equality and range predicates can use secondary B+ Tree indexes; bitmap equality predicates use bitmap indexes.
- `EXPLAIN` reports the selected access path.
- Clean close/reopen persistence.

## Query examples

```python
# AND
 db.select("employees", {"department": "Engineering", "salary": {"$gte": 70000}})

# OR: either clause may match
 db.select("employees", [{"department": "Engineering"}, {"department": "Sales"}])

# Range + ordering + pagination
 db.select("employees", {"salary": {"$gte": 50000, "$lt": 120000}},
           order_by="salary", offset=20, limit=10)
```

## Tests and benchmark

```bash
python -m unittest discover -s tests -v
python benchmarks/scan_vs_index.py
```

The benchmark is a local demonstration, not a general performance guarantee. Results depend on dataset size, machine, and cache state.

# Architecture

Testudo is a persistent, embedded database engine written in Python. It follows a layered architecture that separates query processing, indexing, storage management, memory caching, and disk operations.

The architecture is designed to demonstrate how a database engine processes queries, organizes records, manages indexes, and persists data.

## 1. High-Level Architecture


                  USER / APPLICATION
                          |
                          v
                    DATABASE API
                          |
              +-----------+-----------+
              |                       |
              v                       v
           CATALOG              QUERY PROCESSOR
                                        |
                                        v
                                  QUERY PLANNER
                                        |
                                        v
                                  QUERY EXECUTOR
                                        |
                              +---------+---------+
                              |                   |
                              v                   v
                          TABLE SCAN          INDEX SCAN
                              |                   |
                              +---------+---------+
                                        |
                                        v
                                  INDEX MANAGER
                                        |
                              +---------+---------+
                              |                   |
                              v                   v
                            B+ TREE           BITMAP INDEX
                              |                   |
                              +---------+---------+
                                        |
                                        v
                                  STORAGE ENGINE
                                        |
                      +-----------------+-----------------+
                      |                 |                 |
                      v                 v                 v
                RECORD MANAGER    INDEX MANAGER     PAGE MANAGER
                      |                 |                 |
                      +-----------------+-----------------+
                                        |
                                        v
                                    BUFFER POOL
                                        |
                                        v
                                   DISK MANAGER
                                        |
                                        v
                                   DATABASE FILE
### Recovery Subsystem

The recovery subsystem works alongside the storage layer
## Storage notes

Each page is 4096 bytes. Record pages currently contain a length-prefixed JSON payload. B+ Tree nodes are stored in pages with a binary envelope, while the node body is JSON-encoded. This is intentionally simpler than a production database's packed binary slot/node format; it makes page boundaries and persistence concrete without pretending to implement a complete low-level storage format.

## Limitations (important)

- No SQL parser, joins, aggregates, cost-based optimizer, or server protocol.
- Single-process / single-writer educational design; page pinning is implemented, but this is not a full concurrent transaction or locking system.
- No full ACID transaction manager, rollback, transaction-aware undo/redo, or complete crash recovery. The included WAL is basic page-image logging/replay, not production-grade recovery.
- No checkpointing, MVCC, replication, sharding, or distributed transactions.
- Bitmap indexes are rebuilt from records when the database opens; they are not stored as independent packed bitmap pages.
- The query planner is rule-based. It chooses available indexes but does not estimate costs.
- Deleted record pages and merged B+ Tree pages are not yet reclaimed for reuse.
- The binary B+ Tree page envelope is not a packed binary key/child-pointer slot layout.

## Project structure

See [ARCHITECTURE.md](ARCHITECTURE.md) for component responsibilities and data flow.
