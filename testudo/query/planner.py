class QueryPlanner:
    def plan(self, table_meta, where):
        if where:
            clauses = where if isinstance(where,list) else [where]
            for clause in clauses:
                for col, condition in clause.items():
                    if col in table_meta.get("bitmap_indexes",{}): return {"operator":"BitmapIndexScan","index":col}
                    if col in table_meta.get("indexes",{}): return {"operator":"IndexScan","index":col}
                    if col == table_meta.get("primary_key"): return {"operator":"PrimaryIndexScan","index":"id"}
        return {"operator":"TableScan"}
