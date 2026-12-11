# Testudo Architecture

```text
Python application
       |
   Database API ---------------- Catalog (JSON metadata)
       |
 Query Planner / Executor
       |       |                 
 Table scan  B+ Tree index scan  Bitmap index scan
       \       |                 /
        Record + Index Management
                   |
              Page Manager
                   |
              Buffer Pool  <---- LRU / dirty / pin-unpin
                   |
              Disk Manager
                   |
           data.db (4096-byte pages)

          WAL (basic page-image log/replay)
```

## Components

- **Database API (`core/database.py`)**: table creation, CRUD, index creation, query entry point and lifecycle.
- **Catalog (`core/catalog.py`)**: table schema, primary key, index definitions and B+ Tree root page IDs.
- **Disk Manager (`storage/disk_manager.py`)**: fixed-size page reads and writes.
- **Page Manager (`storage/page_manager.py`)**: page allocation and serialization. Record pages use a length-prefixed JSON payload. B+ Tree pages use a `BTND` binary envelope followed by a JSON node body.
- **B+ Tree (`index/btree.py`)**: page-backed ordered index with linked leaves, split, delete, borrow, merge and root shrink.
- **Bitmap Index (`index/bitmap.py`)**: in-memory row-ID bit sets for low-cardinality values; supports intersection, union and complement.
- **Index Manager (`index/index_manager.py`)**: facade for index creation and retrieval.
- **Buffer Pool (`buffer/buffer_pool.py`)**: LRU page cache, dirty tracking, flush, statistics and pin/unpin.
- **Query Planner/Executor (`query/`)**: selects table, B+ Tree or bitmap access; applies predicates, ordering and pagination.
- **WAL (`recovery/wal.py`)**: basic checksummed page-image logging and startup replay. It is not a complete transaction/recovery implementation.

## Page and index flow

1. A table row is serialized and allocated to a data page.
2. The primary B+ Tree maps the primary-key value to the row page ID.
3. Secondary B+ Trees map indexed values to one or more row page IDs.
4. Bitmap indexes map values to sets of row page IDs and are reconstructed at open from stored rows.
5. Query execution obtains candidate row IDs from an available index or scans the primary tree, reads records through the page/buffer layer, then applies all predicates.
6. Ordered B+ Tree leaves support ordered traversal; range predicates use the index to narrow candidates before final predicate validation.

## Playlist alignment

| Playlist concept | Testudo implementation |
|---|---|
| Introduction / indexing | Embedded database API and primary/secondary indexes |
| B+ Tree | Persistent B+ Tree with insert/search/delete/rebalancing |
| Binary node representation | Binary page envelope; JSON node body (not packed binary slots) |
| Index file / alignment / zeros | Fixed-size page file and length-prefixed page payloads |
| Index storage manager | IndexManager facade and catalog root metadata |
| Cache and locks | LRU cache and pin/unpin; not full concurrent locking |
| Index usage / hexdump | Index scans and EXPLAIN; raw page bytes can be inspected with Python/hex tools |
| Bitmap and non-unique indexes | Bitmap index plus B+ Tree value-to-RID lists |
| Deletion | B+ Tree borrowing, merging and root shrinking |
| Page buffer | Buffer pool with dirty pages and eviction |
| Database operations | CRUD API and query executor |
| Query/logical operations/offset/limit/sort | AND/OR predicates, comparisons, sorting, OFFSET and LIMIT |

## Deliberate boundaries

Testudo is an educational embedded engine. It does not claim full SQL compatibility, ACID transactions, production crash recovery, MVCC, multi-process concurrency, or a cost-based optimizer. These are separate projects beyond the playlist's core scope.
