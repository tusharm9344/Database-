import os, json
from ..storage.disk_manager import DiskManager, PAGE_SIZE
from ..buffer.buffer_pool import BufferPool
from ..storage.page_manager import PageManager
from ..index.btree import BPlusTree
from ..index.bitmap import BitmapIndex
from ..index.index_manager import IndexManager
from ..recovery.wal import WAL
from ..core.catalog import Catalog
from ..query.planner import QueryPlanner
from ..query.executor import QueryExecutor

class Database:
    def __init__(self,path,buffer_capacity=256):
        os.makedirs(path,exist_ok=True); self.path=path
        self.disk=DiskManager(os.path.join(path,"data.db"))
        self.wal=WAL(os.path.join(path,"wal.log"))
        # Redo page images before exposing the page manager.
        for rec in self.wal.records():
            self.disk.write_page(rec["pid"],bytes.fromhex(rec["image"]))
        self.pool=BufferPool(self.disk,buffer_capacity); self.pages=PageManager(self.disk,self.pool)
        self.catalog=Catalog(os.path.join(path,"catalog.json"))
        self.trees={}
        for table,m in self.catalog.tables.items():
            for col,pid in m["tree_roots"].items(): self.trees[(table,col)]=BPlusTree(self.pages,pid)
        self.bitmaps={}
        for table,m in self.catalog.tables.items():
            for col in m.get("bitmap_indexes",{}):
                bitmap=BitmapIndex()
                for rid,row in self._rows(table): bitmap.add(row.get(col),rid)
                self.bitmaps[(table,col)]=bitmap
        self.planner=QueryPlanner(); self.executor=QueryExecutor(self); self.index_manager=IndexManager(self)
    def _index(self,t,c): return self.trees[(t,c)]
    def create_table(self,name,schema,primary_key):
        if name in self.catalog.tables: raise ValueError("table exists")
        if primary_key not in schema: raise ValueError("primary key missing from schema")
        tree=BPlusTree(self.pages); self.trees[(name,"id")]=tree
        self.catalog.tables[name]={"schema":schema,"primary_key":primary_key,"indexes":{},"bitmap_indexes":{},"tree_roots":{"id":tree.root}}
        self.catalog.save()
    def _create_btree_index(self,table,column,unique=False):
        m=self.catalog.tables[table]
        if column not in m["schema"]: raise ValueError("unknown column")
        tree=BPlusTree(self.pages); self.trees[(table,column)]=tree
        for rid,row in self._rows(table):
            val=row.get(column)
            old=tree.get(val)
            if old and unique: raise ValueError("unique constraint violation")
            tree.insert(val,(old or [])+[rid])
        m["indexes"][column]={"unique":unique}; m["tree_roots"][column]=tree.root; self.catalog.save()
        return True
    def create_index(self,table,column,unique=False): return self.index_manager.create_btree(table,column,unique)
    def _create_bitmap_index(self,table,column):
        m=self.catalog.tables[table]
        if column not in m["schema"]: raise ValueError("unknown column")
        if column in m.get("bitmap_indexes",{}): raise ValueError("bitmap index exists")
        bitmap=BitmapIndex()
        for rid,row in self._rows(table): bitmap.add(row.get(column),rid)
        self.bitmaps[(table,column)]=bitmap; m.setdefault("bitmap_indexes",{})[column]={"type":"bitmap"}; self.catalog.save(); return True
    def create_bitmap_index(self,table,column): return self.index_manager.create_bitmap(table,column)
    def _rows(self,t):
        tree=self._index(t,"id")
        for _,rid in tree.items():
            row=self._read_rid(rid)
            if row: yield rid,row
    def _read_rid(self,rid):
        obj=self.pages.read(rid)
        return obj.get("row") if obj else None
    def insert(self,table,row):
        m=self.catalog.tables[table]
        if set(row)-set(m["schema"]): raise ValueError("unknown column")
        pk=m["primary_key"]; key=row[pk]; primary=self._index(table,"id")
        if primary.get(key) is not None: raise ValueError("duplicate primary key")
        rid=self.pages.allocate({"row":row})
        self._log_dirty_pages()
        primary.insert(key,rid)
        for col,im in m["indexes"].items():
            val=row.get(col); tree=self._index(table,col); old=tree.get(val)
            if old and im["unique"]: raise ValueError("unique constraint violation")
            tree.insert(val,(old or [])+[rid])
        for col in m.get("bitmap_indexes",{}): self.bitmaps[(table,col)].add(row.get(col),rid)
        m["tree_roots"]={c:self._index(table,c).root for c in m["tree_roots"]}
        self.catalog.save()
        return rid
    def _log_dirty_pages(self):
        for pid in list(self.pool.dirty):
            self.wal.append_page(pid,bytes(self.pool.frames[pid]))
    def _matches(self,row,where):
        if isinstance(where,list): return any(self._matches(row,clause) for clause in where)
        for k,v in (where or {}).items():
            if isinstance(v,dict):
                for op,x in v.items():
                    if not {"$eq":lambda a:a==x,"$ne":lambda a:a!=x,"$gt":lambda a:a>x,"$gte":lambda a:a>=x,"$lt":lambda a:a<x,"$lte":lambda a:a<=x}[op](row.get(k)): return False
            elif row.get(k)!=v: return False
        return True
    def select(self,table,where=None,columns=None,limit=None,offset=0,order_by=None,descending=False):
        return self.executor.select(table,where,columns,limit,offset,order_by,descending)
    def explain(self,table,where=None): return self.planner.plan(self.catalog.tables[table],where)
    def update(self,table,where,changes):
        rows=self.select(table,where)
        for row in rows:
            pk=self.catalog.tables[table]["primary_key"]; key=row[pk]
            self.delete(table,{pk:key}); row.update(changes); self.insert(table,row)
        return len(rows)
    def delete(self,table,where):
        rows=self.select(table,where); m=self.catalog.tables[table]
        primary=self._index(table,"id")
        for row in rows:
            pk=row[m["primary_key"]]
            rid=primary.get(pk)
            if rid is None:
                continue
            # Remove the key from the primary B+ Tree rather than leaving a
            # tombstone entry. The record page remains allocated for now.
            primary.delete(pk)
            self.pages.write(rid,{"row":None})
            for col in m["indexes"]:
                val=row.get(col); tree=self._index(table,col); vals=tree.get(val) or []
                remaining=[x for x in vals if x!=rid]
                if remaining: tree.insert(val,remaining)
                else: tree.delete(val)
            for col in m.get("bitmap_indexes",{}): self.bitmaps[(table,col)].remove(row.get(col),rid)
        for (tree_table,col),tree in self.trees.items():
            if tree_table==table:
                m["tree_roots"][col]=tree.root
        self._log_dirty_pages()
        self.catalog.save()
        return len(rows)
    def transaction(self):
        # Basic API transaction placeholder is intentionally not exposed as ACID.
        return _Transaction(self)
    def close(self):
        self._log_dirty_pages(); self.pool.flush_all()
        for (t,c),tree in self.trees.items(): self.catalog.tables[t]["tree_roots"][c]=tree.root
        self.catalog.save(); self.wal.close(); self.disk.close()
    def __enter__(self): return self
    def __exit__(self,*a): self.close()

class _Transaction:
    def __init__(self,db): self.db=db; self.ops=[]
    def __enter__(self): return self
    def insert(self,t,row): self.ops.append(("insert",t,row))
    def __exit__(self,typ,val,tb):
        if typ is None:
            for op,t,row in self.ops:
                if op=="insert": self.db.insert(t,row)
