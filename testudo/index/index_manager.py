"""Coordinates B+ Tree and bitmap index metadata for a table."""
class IndexManager:
    def __init__(self, database): self.database=database
    def create_btree(self, table, column, unique=False): return self.database._create_btree_index(table,column,unique)
    def create_bitmap(self, table, column): return self.database._create_bitmap_index(table,column)
    def get(self, table, column): return self.database.trees.get((table,column))
