from collections import OrderedDict
import threading

class BufferPool:
    def __init__(self, disk, capacity=32):
        if capacity < 1: raise ValueError("capacity must be positive")
        self.disk=disk; self.capacity=capacity; self.frames=OrderedDict()
        self.dirty=set(); self.hits=0; self.misses=0; self.evictions=0; self.pinned=set(); self.lock=threading.RLock()
    def get(self, pid):
        if pid in self.frames:
            self.hits += 1; self.frames.move_to_end(pid); return self.frames[pid]
        self.misses += 1
        if len(self.frames)>=self.capacity:
            old=next((p for p in self.frames if p not in self.pinned),None)
            if old is None: raise RuntimeError("all buffer frames are pinned")
            self._flush(old); self.frames.pop(old); self.evictions+=1
        self.frames[pid]=bytearray(self.disk.read_page(pid))
        return self.frames[pid]
    def mark_dirty(self,pid): self.dirty.add(pid)
    def pin(self,pid):
        self.get(pid); self.pinned.add(pid); return self.frames[pid]
    def unpin(self,pid):
        if pid not in self.pinned: raise ValueError("page is not pinned")
        self.pinned.remove(pid)
    def _flush(self,pid):
        if pid in self.dirty:
            self.disk.write_page(pid, bytes(self.frames[pid])); self.dirty.discard(pid)
    def flush_all(self):
        for pid in list(self.frames): self._flush(pid)
    def clear(self):
        if self.pinned: raise RuntimeError("cannot clear buffer pool with pinned pages")
        self.flush_all(); self.frames.clear()
    def stats(self):
        return {"hits":self.hits,"misses":self.misses,"evictions":self.evictions,"pinned":len(self.pinned)}
