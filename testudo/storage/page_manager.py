import json, struct
from .disk_manager import PAGE_SIZE

class PageManager:
    def __init__(self, disk, pool):
        self.disk=disk; self.pool=pool
        self.next_id=disk.page_count()
    def read(self,pid):
        raw=bytes(self.pool.get(pid))
        if raw[:4] == b"BTND":
            n=struct.unpack(">I",raw[4:8])[0]
            if n > PAGE_SIZE-8: raise ValueError("corrupt B+ Tree node page")
            return json.loads(raw[8:8+n])
        n=struct.unpack(">I",raw[:4])[0]
        if n==0: return None
        if n>PAGE_SIZE-4: raise ValueError("corrupt page length")
        return json.loads(raw[4:4+n])
    def write(self,pid,obj):
        payload=json.dumps(obj,separators=(",",":"),sort_keys=True).encode()
        if len(payload)>PAGE_SIZE-4: raise ValueError("page payload too large")
        frame=self.pool.get(pid)
        if isinstance(obj,dict) and "leaf" in obj and "keys" in obj:
            if len(payload)>PAGE_SIZE-8: raise ValueError("B+ Tree node exceeds page size")
            frame[:]=b"BTND"+struct.pack(">I",len(payload))+payload+b"\0"*(PAGE_SIZE-8-len(payload))
        else:
            frame[:]=struct.pack(">I",len(payload))+payload+b"\0"*(PAGE_SIZE-4-len(payload))
        self.pool.mark_dirty(pid)
    def allocate(self,obj):
        pid=self.next_id; self.next_id+=1
        self.write(pid,obj); return pid
