# Testudo — A Persistent Embedded Database Engine in Python

**Testudo** is a lightweight, educational database engine built from scratch in Python to explore the internal workings of database systems.

It implements core database concepts including persistent B+ Tree indexes, page-oriented storage, buffer pool management, bitmap indexes, query planning, and basic write-ahead logging.

Rather than relying on an existing database engine, Testudo demonstrates how records are stored, indexed, retrieved, cached, and persisted at a lower level.

> **Project type:** Embedded Database Engine  
> **Language:** Python  
> **Storage model:** Page-oriented persistent storage  
> **Indexing:** B+ Tree and Bitmap Indexes  
> **Buffer management:** LRU Buffer Pool  
> **Status:** Educational MVP

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [How It Works](#how-it-works)
- [Storage Engine](#storage-engine)
- [Indexing System](#indexing-system)
- [Buffer Pool](#buffer-pool)
- [Query Processing](#query-processing)
- [Write-Ahead Logging](#write-ahead-logging)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Query Examples](#query-examples)
- [Database Operations](#database-operations)
- [Inspecting Database Pages](#inspecting-database-pages)
- [Testing and Benchmarking](#testing-and-benchmarking)
- [Project Structure](#project-structure)
- [Design Decisions](#design-decisions)
- [Current Limitations](#current-limitations)
- [Learning Resources](#learning-resources)

---

## Overview

Testudo is an embedded database engine that runs directly inside a Python application.

It provides a simple database API while implementing several important database internals:

- Persistent page-based storage.
- B+ Tree indexing with insertion, deletion, and rebalancing.
- Primary and secondary indexes.
- Unique and non-unique indexes.
- Bitmap indexing for low-cardinality data.
- LRU-based buffer pool management.
- Query planning and execution.
- Filtering, sorting, OFFSET, and LIMIT.
- Basic checksummed write-ahead logging and page replay.

The project is inspired by the concepts covered in Code With Sep's **Write a Database from Scratch** playlist.

Testudo is designed as a learning and engineering project, not as a replacement for production databases such as PostgreSQL or SQLite.

---

## Key Features

| Feature | Description |
|---|---|
| Persistent Storage | Stores database data in fixed-size 4096-byte pages. |
| B+ Tree | Supports search, insertion, deletion, splitting, borrowing, merging, and root shrinking. |
| Primary Index | Maps primary-key values to record page IDs. |
| Secondary Index | Supports indexing on additional table columns. |
| Non-Unique Index | Allows multiple records to share the same indexed value. |
| Bitmap Index | Uses sets of record IDs to support equality and set operations. |
| Buffer Pool | Caches frequently accessed pages in memory. |
| LRU Eviction | Evicts eligible least-recently-used pages when the buffer is full. |
| Dirty Page Management | Tracks modified pages and flushes them to disk. |
| Pin/Unpin | Prevents pinned pages from being evicted. |
| Query Planner | Selects between table scans and available index scans. |
| Query Executor | Executes filtering, sorting, and pagination operations. |
| WAL | Provides basic checksummed page-image logging and replay. |
| EXPLAIN | Displays the selected query access path. |

---

## Architecture

Testudo follows a layered architecture that separates the database API, query processing, indexing, storage management, memory caching, and disk operations.

### High-Level Architecture

```text
                 USER / APPLICATION
                         |
                         v
                   DATABASE API
                         |
              +----------+----------+
              |                     |
              v                     v
           CATALOG            QUERY PROCESSOR
                                    |
                                    v
                              QUERY PLANNER
                                    |
                                    v
                              QUERY EXECUTOR
                                    |
                         +----------+----------+
                         |                     |
                         v                     v
                     TABLE SCAN            INDEX SCAN
                         |                     |
                         +----------+----------+
                                    |
                                    v
                               INDEX MANAGER
                                    |
                         +----------+----------+
                         |                     |
                         v                     v
                       B+ TREE             BITMAP INDEX
                         |                     |
                         +----------+----------+
                                    |
                                    v
                               PAGE MANAGER
                                    |
                                    v
                                BUFFER POOL
                                    |
                                    v
                               DISK MANAGER
                                    |
                                    v
                               DATABASE FILE
```

### Recovery Subsystem

The recovery subsystem works alongside the storage layer.

```text
             DATABASE PAGE CHANGES
                       |
                       v
                      WAL
            (Write-Ahead Logging)
                       |
                       v
               CHECKSUMMED LOG
                       |
                       v
               RECOVERY MANAGER
                       |
                       v
                 PAGE REPLAY
```

### Component Responsibilities

| Component | Responsibility |
|---|---|
| Database API | Exposes table creation, CRUD, indexing, querying, and database lifecycle operations. |
| Catalog | Stores table schemas, primary keys, index metadata, and B+ Tree root page IDs. |
| Query Planner | Selects an access path based on available indexes and query conditions. |
| Query Executor | Retrieves candidate records and applies query operations. |
| B+ Tree | Provides ordered indexing and efficient key lookup. |
| Bitmap Index | Maintains record-ID sets for indexed values. |
| Index Manager | Provides a common interface for index creation and retrieval. |
| Page Manager | Allocates, reads, writes, and serializes database pages. |
| Buffer Pool | Caches pages and manages eviction, dirty tracking, and pinning. |
| Disk Manager | Performs physical page reads and writes. |
| WAL | Records checksummed page images for basic redo replay. |
| Recovery Manager | The database initialization path replays valid WAL page images before exposing the page manager. |

---

## How It Works

Consider an application executing:

```python
db.select(
    "users",
    where={"age": {"$gt": 25}},
    order_by="age",
    offset=10,
    limit=5
)
```

The query passes through the following stages:

```text
Application
     |
     v
Database API
     |
     v
Query Planner
     |
     | Selects an access path
     |
     v
Query Executor
     |
     +---------------------+
     |                     |
     v                     v
  Table Scan            Index Scan
                           |
                           v
                        B+ Tree
                           |
                           v
                    Candidate Record IDs
                           |
     +---------------------+
     |
     v
   Page Manager
     |
     v
   Buffer Pool
     |
     +---------------------+
     |                     |
     v                     v
  Cache Hit             Cache Miss
                           |
                           v
                      Disk Manager
                           |
     +---------------------+
     |
     v
 Record Retrieval
     |
     v
 Predicate Validation
     |
     v
 Sorting / Projection
     |
     v
 OFFSET / LIMIT
     |
     v
 Query Results
```

The query executor retrieves candidate record IDs using an available index when possible. It then reads the corresponding records and validates the complete query conditions before returning results.

If a suitable index is unavailable, it falls back to a table scan.

---

## Storage Engine

Testudo uses a page-oriented storage model.

Instead of treating the database file as one large collection of records, it divides storage into fixed-size pages.

### Page Configuration

```text
PAGE_SIZE = 4096 bytes
```

The database file contains pages managed through the disk manager and page manager.

### Page Representation

```text
               DATABASE FILE
                     |
          +----------+----------+
          |                     |
          v                     v
       DATA PAGES            INDEX PAGES
          |                     |
          v                     v
     JSON RECORDS           B+ TREE NODES
                                |
                                v
                          BINARY ENVELOPE
                                |
                                v
                           JSON PAYLOAD
```

**Record pages:**
- Store serialized record data.
- Use a length-prefixed JSON payload.
- Are accessed through the page manager.

**B+ Tree pages:**
- Store persistent B+ Tree nodes.
- Use a binary envelope containing a `BTND` magic value and payload length.
- Store the node body as JSON.

The binary envelope makes page structure and boundaries concrete while keeping the internal node representation simpler than a fully packed binary format.

### Record Storage Flow

When a record is inserted:

1. The database validates the record against the table schema.
2. The page manager allocates a record page.
3. The record is serialized and stored.
4. The primary B+ Tree maps the primary-key value to the record page ID.
5. Available secondary indexes are updated.
6. The catalog is updated with the current index root page IDs.

---

## Indexing System

Testudo implements two indexing structures: B+ Trees and Bitmap Indexes.

### 1. B+ Tree Index

The B+ Tree is the primary ordered indexing structure.

It supports:

- Key lookup.
- Insertion.
- Leaf node splitting.
- Internal node splitting.
- Linked leaf traversal.
- Ordered iteration.
- Deletion.
- Sibling borrowing.
- Node merging.
- Root shrinking.

Simplified structure:

```text
                  [30 | 60]
                 /    |    \
                /     |     \
               v      v      v

          [10,20] [30,40,50] [60,70,80]
              <------ Linked Leaves ------>
```

B+ Tree leaves are linked, allowing ordered traversal of indexed keys.

### 2. Primary Index

The primary B+ Tree maps primary-key values to record page IDs.

```text
Primary Key
     |
     v
  B+ Tree
     |
     v
 Record Page ID
     |
     v
  Actual Record
```

### 3. Secondary Index

Secondary indexes allow records to be searched using columns other than the primary key.

For example:

```text
Table: employees

ID    Name      Department
1     Asha      Engineering
2     Rahul     Sales
3     Neha      Engineering
```

A secondary index on `department` maps values to multiple record IDs:

```text
Engineering ---> [RID 1, RID 3]
Sales       ---> [RID 2]
```

Testudo supports both unique and non-unique secondary B+ Tree indexes.

### 4. Bitmap Index

Bitmap indexes represent record membership using sets of record IDs.

For example:

```text
Department = Engineering
     |
     v
  {1, 3}

Department = Sales
     |
     v
   {2}
```

Supported operations include:

- Equality lookup.
- AND / intersection.
- OR / union.
- NOT / complement.

Bitmap indexes are most suitable for columns with relatively low cardinality.

**Implementation note:** Bitmap indexes currently exist in memory and are rebuilt from stored records when the database opens. They are not persisted as independent bitmap pages.

---

## Buffer Pool

The buffer pool reduces repeated disk access by caching database pages in memory.

Instead of reading a page from disk every time it is required, Testudo checks whether the page is already available in the buffer pool.

### Buffer Pool Flow

```text
             PAGE REQUEST
                  |
                  v
              BUFFER POOL
                  |
             +----+----+
             |         |
             v         v
          CACHE HIT  CACHE MISS
             |         |
             |         v
             |     DISK MANAGER
             |         |
             +----+----+
                  |
                  v
              PAGE DATA
```

### LRU Eviction

Testudo uses a Least Recently Used (LRU) eviction policy.

When the buffer pool reaches capacity:

1. It searches for the least recently used page.
2. It skips pinned pages.
3. If the selected page is dirty, it flushes the page to disk.
4. It removes the page from the buffer pool.
5. It loads the requested page.

If every page is pinned, the buffer pool raises an error instead of evicting a pinned page.

### Buffer Pool Features

- LRU page eviction.
- Dirty-page tracking.
- Explicit flushing.
- Pin/unpin protection.
- Cache hit and miss counters.
- Eviction statistics.

---

## Query Processing

Testudo provides a lightweight query interface without implementing a full SQL parser.

### Query Planner

The query planner chooses an available access path:

- Table Scan.
- Primary Index Scan.
- Secondary B+ Tree Index Scan.
- Bitmap Index Scan.

The planner is rule-based rather than cost-based.

### Query Executor

The executor handles:

- Equality predicates.
- Comparison predicates.
- AND conditions.
- OR conditions.
- Sorting.
- Column projection.
- OFFSET.
- LIMIT.

### Supported Comparison Operators

| Operator | Meaning |
|---|---|
| `$eq` | Equal to |
| `$ne` | Not equal to |
| `$gt` | Greater than |
| `$gte` | Greater than or equal to |
| `$lt` | Less than |
| `$lte` | Less than or equal to |

### AND Conditions

Multiple conditions in one dictionary are combined using AND.

```python
db.select(
    "employees",
    where={
        "department": "Engineering",
        "salary": {"$gte": 70000}
    }
)
```

### OR Conditions

A list of condition dictionaries represents OR.

```python
db.select(
    "employees",
    where=[
        {"department": "Engineering"},
        {"department": "Sales"}
    ]
)
```

### Sorting and Pagination

```python
db.select(
    "employees",
    where={"salary": {"$gte": 50000}},
    order_by="salary",
    descending=True,
    offset=10,
    limit=5
)
```

### EXPLAIN

Testudo exposes an `explain()` method to inspect the selected access path.

```python
print(
    db.explain(
        "employees",
        {"salary": {"$gte": 50000}}
    )
)
```

This helps demonstrate whether a query is using an index or a table scan.

---

## Write-Ahead Logging

Testudo includes a simplified Write-Ahead Logging implementation.

The WAL stores page images with checksums.

### WAL Flow

```text
          PAGE MODIFICATION
                  |
                  v
             WAL APPEND
                  |
                  v
          CHECKSUMMED RECORD
                  |
                  v
             LOG FLUSH
                  |
                  v
           PAGE PERSISTENCE
```

During database initialization:

1. The WAL is opened.
2. Valid log records are read.
3. Each valid page image is replayed to the database file.
4. The page manager and buffer pool are initialized.

This is a basic redo-only page-image logging mechanism.

It is not a complete transaction-aware recovery system and does not provide full ACID guarantees.

---

## Installation

### Requirements

- Python 3.11 or later.
- Git.
- No external database server required.

### Clone the Repository

```bash
git clone <YOUR_REPOSITORY_URL>
cd testudo-database-engine
```

### Create a Virtual Environment

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows**

```bash
python -m venv .venv
.venv\Scripts\activate
```

### Install Testudo

```bash
pip install -e .
```

---

## Quick Start

The following example creates a database, inserts records, creates indexes, executes a query, and inspects the query plan.

```python
from testudo import Database

# Initialize database
db = Database("company_data")

# Create table
db.create_table(
    "employees",
    {
        "id": "int",
        "name": "str",
        "department": "str",
        "salary": "int"
    },
    primary_key="id"
)

# Insert records
db.insert(
    "employees",
    {
        "id": 1,
        "name": "Asha",
        "department": "Engineering",
        "salary": 90000
    }
)

db.insert(
    "employees",
    {
        "id": 2,
        "name": "Rahul",
        "department": "Sales",
        "salary": 60000
    }
)

db.insert(
    "employees",
    {
        "id": 3,
        "name": "Neha",
        "department": "Engineering",
        "salary": 80000
    }
)

# Create secondary B+ Tree index
db.create_index("employees", "salary")

# Create bitmap index
db.create_bitmap_index("employees", "department")

# Execute query
rows = db.select(
    "employees",
    where={"salary": {"$gte": 70000}},
    order_by="salary",
    descending=True
)

print("Query Results:", rows)

# Inspect query plan
print(
    "Query Plan:",
    db.explain("employees", {"salary": {"$gte": 70000}})
)

# Inspect buffer pool statistics
print("Buffer Pool:", db.pool.stats())

# Close database
db.close()
```

### Expected Behavior

The query returns employees whose salary is at least 70,000, sorted in descending order.

The `explain()` method reports the selected access path.

---

## Query Examples

### Equality Search

```python
db.select(
    "employees",
    where={"department": "Engineering"}
)
```

### Range Search

```python
db.select(
    "employees",
    where={"salary": {"$gt": 60000}}
)
```

### Multiple Conditions (AND)

```python
db.select(
    "employees",
    where={
        "department": "Engineering",
        "salary": {"$gte": 70000}
    }
)
```

### Multiple Conditions (OR)

```python
db.select(
    "employees",
    where=[
        {"department": "Engineering"},
        {"department": "Sales"}
    ]
)
```

### Sorting

```python
db.select(
    "employees",
    order_by="salary",
    descending=True
)
```

### Pagination

```python
db.select(
    "employees",
    offset=10,
    limit=5
)
```

### Column Projection

```python
db.select(
    "employees",
    columns=["name", "salary"]
)
```

---

## Database Operations

Testudo exposes a simple Python API.

| Method | Description |
|---|---|
| `Database(path)` | Opens or creates a database directory. |
| `create_table()` | Creates a table with a schema and primary key. |
| `insert()` | Inserts a record. |
| `select()` | Retrieves records using optional conditions. |
| `update()` | Updates matching records. |
| `delete()` | Deletes matching records. |
| `create_index()` | Creates a secondary B+ Tree index. |
| `create_bitmap_index()` | Creates a bitmap index. |
| `explain()` | Displays the selected query access path. |
| `close()` | Flushes and closes database resources. |

### Persistence

The database can be reopened using the same directory:

```python
db = Database("company_data")

# Perform database operations

db.close()
```

Reopening the same database directory loads its catalog and persistent B+ Tree structures.

---

## Inspecting Database Pages

Testudo includes a small utility for inspecting the raw database file.

Run:

```bash
python examples/inspect_pages.py company_data/data.db
```

The script prints a hexadecimal preview of the database header and individual pages.

This is useful for understanding:

- Page boundaries.
- Fixed-size page storage.
- Binary page envelopes.
- Serialized payloads.
- How database files look at the byte level.

---

## Testing and Benchmarking

### Run the Test Suite

```bash
python -m unittest discover -s tests -v
```

The tests cover:

- B+ Tree insertion and range traversal.
- B+ Tree deletion and rebalancing.
- B+ Tree persistence.
- Binary page envelope.
- Buffer pool LRU eviction.
- Buffer pinning.
- CRUD operations.
- Database restart persistence.
- Unique secondary indexes.
- Bitmap indexing and OR queries.
- Sorting, filtering, OFFSET, and LIMIT.

### Run the Benchmark

```bash
python benchmarks/scan_vs_index.py
```

The benchmark compares table-scan and index-scan execution for a sample dataset.

Benchmark results are intended as a local demonstration of access-path differences, not as a general performance guarantee. Actual results depend on dataset size, machine configuration, and cache state.

---

## Project Structure

```text
testudo-database-engine/
│
├── examples/
│   ├── quickstart.py
│   └── inspect_pages.py
│
├── testudo/
│   │
│   ├── core/
│   │   ├── database.py
│   │   └── catalog.py
│   │
│   ├── storage/
│   │   ├── disk_manager.py
│   │   └── page_manager.py
│   │
│   ├── index/
│   │   ├── btree.py
│   │   ├── bitmap.py
│   │   └── index_manager.py
│   │
│   ├── buffer/
│   │   └── buffer_pool.py
│   │
│   ├── query/
│   │   ├── planner.py
│   │   └── executor.py
│   │
│   ├── recovery/
│   │   └── wal.py
│   │
│   └── __init__.py
│
├── tests/
│   └── test_engine.py
│
├── benchmarks/
│   └── scan_vs_index.py
│
├── README.md
├── ARCHITECTURE.md
└── pyproject.toml
```

### Important Modules

| Module | Purpose |
|---|---|
| `core/database.py` | Main database interface and CRUD operations. |
| `core/catalog.py` | Table and index metadata management. |
| `storage/disk_manager.py` | Physical page-level disk I/O. |
| `storage/page_manager.py` | Page allocation and serialization. |
| `index/btree.py` | Persistent B+ Tree implementation. |
| `index/bitmap.py` | Bitmap index operations. |
| `index/index_manager.py` | Index management interface. |
| `buffer/buffer_pool.py` | LRU buffer pool and page caching. |
| `query/planner.py` | Query access-path selection. |
| `query/executor.py` | Query execution and result processing. |
| `recovery/wal.py` | Checksummed page-image logging and replay. |

---

## Design Decisions

| Decision | Reason |
|---|---|
| Python implementation | Keeps the project approachable while allowing exploration of database internals. |
| Fixed-size 4096-byte pages | Provides a consistent unit for storage and caching. |
| B+ Tree indexing | Supports ordered lookups and range queries. |
| Linked leaf nodes | Enables ordered traversal of indexed values. |
| Secondary indexes | Allows lookups using non-primary-key columns. |
| Bitmap indexes | Demonstrates set-based indexing for low-cardinality data. |
| LRU buffer pool | Reduces repeated disk reads by caching pages. |
| Pin/unpin | Protects pages from eviction while they are in use. |
| Rule-based query planner | Demonstrates the separation between query planning and execution. |
| WAL page images | Demonstrates basic logging and redo replay. |
| Embedded architecture | Avoids the need for a separate database server process. |

---

## Current Limitations

Testudo is an educational database engine. Its scope is intentionally smaller than that of a production database.

The following features are not currently implemented:

- Full SQL parser and SQL compatibility.
- Joins and aggregate functions.
- Cost-based query optimization.
- Full ACID transaction management.
- Transaction rollback and undo logging.
- MVCC.
- Complete concurrent locking and multi-writer support.
- Production-grade crash recovery.
- WAL checkpointing.
- Replication and sharding.
- Distributed transactions.
- Page reclamation and reuse after deletion.

### Implementation-Specific Boundaries

1. **B+ Tree representation:** The page uses a binary envelope, but the node body is JSON rather than a fully packed binary key/child-pointer layout.

2. **Bitmap persistence:** Bitmap indexes are rebuilt from stored records during database initialization rather than stored as independent bitmap pages.

3. **WAL:** The implementation uses checksummed redo-only page images. It does not provide transaction-aware undo/redo or complete crash recovery.

4. **Concurrency:** Buffer pool pinning and an internal lock are implemented, but there is no complete database-level concurrent transaction or locking system.

5. **Query optimization:** The planner follows predefined rules and does not estimate query costs.

These boundaries are important when comparing Testudo with production database systems.

---

## Learning Resources

Testudo was developed around concepts covered in:

**Code With Sep — Write a Database from Scratch**

The project explores concepts including:

- Database indexing.
- B+ Tree implementation.
- Page and node representation.
- Index storage management.
- Caching and buffer management.
- Bitmap indexes.
- B+ Tree deletion and rebalancing.
- Database operations.
- Query filtering and logical operations.
- Sorting, OFFSET, and LIMIT.

The implementation is an independent educational project inspired by these database internals concepts.

---

## Project Goal

The goal of Testudo is to understand what happens behind a database API.

Instead of treating a database as a black box, the project explores how records are represented, how indexes locate them, how pages move between disk and memory, how queries are executed, and how basic recovery mechanisms work.

**Testudo is a hands-on exploration of database internals, storage engines, indexing, and query execution.**
