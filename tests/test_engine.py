import tempfile, unittest
from testudo import Database
from testudo.storage.disk_manager import DiskManager
from testudo.buffer.buffer_pool import BufferPool
from testudo.storage.page_manager import PageManager
from testudo.index.btree import BPlusTree

class EngineTests(unittest.TestCase):
    def test_btree_split_and_range(self):
        with tempfile.TemporaryDirectory() as d:
            disk=DiskManager(d+"/x.db"); pool=BufferPool(disk,4); pages=PageManager(disk,pool)
            tree=BPlusTree(pages,max_keys=4)
            for i in range(100): tree.insert(i,i*10)
            self.assertEqual(tree.get(57),570)
            self.assertEqual(len(tree.items()),100)
            pool.flush_all(); disk.close()
    def test_crud_index_restart(self):
        with tempfile.TemporaryDirectory() as d:
            db=Database(d); db.create_table("u",{"id":"int","email":"str","age":"int"},"id")
            for i in range(30): db.insert("u",{"id":i,"email":f"{i}@x","age":20+i})
            db.create_index("u","email",unique=True)
            self.assertEqual(db.select("u",{"email":"12@x"})[0]["id"],12)
            self.assertEqual(db.explain("u",{"email":"12@x"})["operator"],"IndexScan")
            db.close()
            db=Database(d)
            self.assertEqual(len(db.select("u")),30)
            db.close()
    def test_unique_index(self):
        with tempfile.TemporaryDirectory() as d:
            db=Database(d); db.create_table("u",{"id":"int","email":"str"},"id")
            db.create_index("u","email",unique=True)
            db.insert("u",{"id":1,"email":"a"})
            with self.assertRaises(ValueError): db.insert("u",{"id":2,"email":"a"})
            db.close()
    def test_btree_delete_rebalance_randomized(self):
        import random
        for max_keys in (3, 4, 5, 8, 12):
            with self.subTest(max_keys=max_keys), tempfile.TemporaryDirectory() as d:
                disk=DiskManager(d+"/x.db"); pool=BufferPool(disk,64); pages=PageManager(disk,pool)
                tree=BPlusTree(pages,max_keys=max_keys); expected={}
                rng=random.Random(2026 + max_keys)
                operations=list(range(250))
                rng.shuffle(operations)
                for key in operations:
                    tree.insert(key, key*10); expected[key]=key*10
                self.assertEqual(tree.items(), sorted(expected.items()))
                for key, value in expected.items(): self.assertEqual(tree.get(key), value)
                rng.shuffle(operations)
                for key in operations:
                    self.assertTrue(tree.delete(key))
                    expected.pop(key)
                    self.assertEqual(tree.items(), sorted(expected.items()))
                    for probe in (0, 37, 124, 249):
                        self.assertEqual(tree.get(probe), expected.get(probe))
                    self.assertFalse(tree.delete(key))
                self.assertEqual(tree.items(), [])
                # The empty root must remain reusable.
                for key in range(50): tree.insert(key, -key)
                self.assertEqual(tree.items(), [(k,-k) for k in range(50)])
                pool.flush_all(); disk.close()

    def test_btree_delete_persistence_and_reinsert(self):
        with tempfile.TemporaryDirectory() as d:
            db=Database(d); db.create_table("u",{"id":"int","email":"str","age":"int"},"id")
            for i in range(120):
                db.insert("u",{"id":i,"email":f"{i % 15}@x","age":20+i})
            db.create_index("u","email")
            deleted=0
            for key in range(20,100): deleted += db.delete("u",{"id":key})
            self.assertEqual(deleted,80)
            self.assertEqual(len(db.select("u")),40)
            self.assertEqual([r["id"] for r in db.select("u",{"email":"5@x"})], [5,110])
            self.assertEqual([r["id"] for r in db.select("u",{"email":"1@x"})], [1,16,106])
            db.close()
            db=Database(d)
            self.assertEqual(len(db.select("u")),40)
            self.assertEqual(db.select("u",{"id":50}),[])
            db.insert("u",{"id":50,"email":"reinsert@x","age":99})
            self.assertEqual(db.select("u",{"email":"reinsert@x"})[0]["id"],50)
            self.assertEqual(db.delete("u",{"email":"reinsert@x"}),1)
            db.close()

    def test_delete_all_records_and_update(self):
        with tempfile.TemporaryDirectory() as d:
            db=Database(d); db.create_table("u",{"id":"int","email":"str"},"id")
            db.create_index("u","email")
            for i in range(40): db.insert("u",{"id":i,"email":f"e{i}"})
            self.assertEqual(db.update("u",{"id":10},{"email":"changed"}),1)
            self.assertEqual(db.select("u",{"email":"e10"}),[])
            self.assertEqual(db.select("u",{"email":"changed"})[0]["id"],10)
            self.assertEqual(db.delete("u",{}),40)
            self.assertEqual(db.select("u"),[])
            db.insert("u",{"id":999,"email":"fresh"})
            self.assertEqual(db.select("u"),[{"id":999,"email":"fresh"}])
            db.close()

    def test_lru(self):
        with tempfile.TemporaryDirectory() as d:
            disk=DiskManager(d+"/x.db"); pool=BufferPool(disk,1); pages=PageManager(disk,pool)
            pages.allocate({"x":1}); pages.allocate({"x":2})
            pages.read(0); pages.read(1); pages.read(0)
            self.assertGreater(pool.stats()["evictions"],0); disk.close()

    def test_bitmap_index_and_boolean_query(self):
        with tempfile.TemporaryDirectory() as d:
            db=Database(d); db.create_table("people",{"id":"int","team":"str","age":"int"},"id")
            for i in range(20): db.insert("people",{"id":i,"team":"red" if i%2==0 else "blue","age":20+i})
            db.create_bitmap_index("people","team")
            self.assertEqual(len(db.select("people",{"team":"red"})),10)
            self.assertEqual(len(db.select("people",[{"team":"red"},{"id":{"$eq":1}}])),11)
            db.close()
            db=Database(d); self.assertEqual(len(db.select("people",{"team":"blue"})),10); db.close()

    def test_range_sort_offset_limit(self):
        with tempfile.TemporaryDirectory() as d:
            db=Database(d); db.create_table("items",{"id":"int","score":"int"},"id")
            for i in range(30): db.insert("items",{"id":i,"score":i*3})
            db.create_index("items","score")
            got=db.select("items",{"score":{"$gte":30,"$lte":60}},order_by="score",offset=2,limit=3)
            self.assertEqual([r["score"] for r in got],[36,39,42])
            db.close()

    def test_buffer_pin_prevents_eviction(self):
        with tempfile.TemporaryDirectory() as d:
            disk=DiskManager(d+"/x.db"); pool=BufferPool(disk,1); pages=PageManager(disk,pool)
            a=pages.allocate({"a":1}); b=pages.allocate({"b":2})
            pool.pin(a)
            with self.assertRaises(RuntimeError): pool.get(b)
            pool.unpin(a); pool.get(b); disk.close()

    def test_btree_nodes_use_binary_page_envelope(self):
        with tempfile.TemporaryDirectory() as d:
            disk=DiskManager(d+"/x.db"); pool=BufferPool(disk,8); pages=PageManager(disk,pool)
            tree=BPlusTree(pages); tree.insert(7,"seven")
            raw=bytes(pool.get(tree.root))
            self.assertEqual(raw[:4],b"BTND")
            self.assertEqual(tree.get(7),"seven")
            disk.close()

if __name__=="__main__": unittest.main()
