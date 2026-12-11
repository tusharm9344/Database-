class QueryExecutor:
    def __init__(self, db): self.db=db
    def select(self, table, where=None, columns=None, limit=None, offset=0, order_by=None, descending=False):
        meta=self.db.catalog.tables[table]
        clauses = where if isinstance(where,list) else [where or {}]
        candidate_ids=None
        # A list of clauses means OR; keys inside a clause are AND.
        for clause in clauses:
            ids=None
            for col, condition in clause.items():
                op, value = next(iter(condition.items())) if isinstance(condition,dict) else ("$eq",condition)
                found=None
                if col in meta.get("bitmap_indexes",{}) and op=="$eq":
                    found=self.db.bitmaps[(table,col)].equals(value)
                elif col==meta.get("primary_key") and op=="$eq":
                    rid=self.db._index(table,"id").get(value); found=set() if rid is None else {rid}
                elif col in meta.get("indexes",{}):
                    tree=self.db._index(table,col)
                    if op=="$eq": found=set(tree.get(value) or [])
                    elif op in ("$gt","$gte","$lt","$lte"):
                        found=set()
                        for key, rids in tree.items():
                            ok={"$gt":key>value,"$gte":key>=value,"$lt":key<value,"$lte":key<=value}[op]
                            if ok: found.update(rids)
                if found is not None: ids=found if ids is None else ids & found
            if ids is not None: candidate_ids=ids if candidate_ids is None else candidate_ids | ids
        if candidate_ids is None:
            rows=[r for _,r in self.db._rows(table)]
        else:
            rows=[self.db._read_rid(rid) for rid in sorted(candidate_ids)]
        rows=[r for r in rows if r and self.db._matches(r,where)]
        if order_by:
            rows.sort(key=lambda r:(r.get(order_by) is None,r.get(order_by)),reverse=descending)
        if offset: rows=rows[offset:]
        if columns: rows=[{k:r.get(k) for k in columns} for r in rows]
        return rows[:limit] if limit is not None else rows
