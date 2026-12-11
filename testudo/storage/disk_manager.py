import os
PAGE_SIZE = 4096
MAGIC = b"TESTUDO1"

class DiskManager:
    def __init__(self, path):
        self.path = path
        fresh = not os.path.exists(path)
        self.file = open(path, "r+b" if not fresh else "w+b")
        if fresh:
            self.file.write(MAGIC + b"\0" * (PAGE_SIZE-len(MAGIC)))
            self.file.flush(); os.fsync(self.file.fileno())
        self.file.seek(0)
        if self.file.read(len(MAGIC)) != MAGIC:
            raise ValueError("Not a Testudo database")
    def read_page(self, pid):
        self.file.seek(PAGE_SIZE*(pid+1))
        data = self.file.read(PAGE_SIZE)
        return data if len(data)==PAGE_SIZE else b"\0"*PAGE_SIZE
    def write_page(self, pid, data):
        if len(data) != PAGE_SIZE: raise ValueError("page must be 4096 bytes")
        self.file.seek(PAGE_SIZE*(pid+1)); self.file.write(data)
        self.file.flush(); os.fsync(self.file.fileno())
    def page_count(self):
        self.file.seek(0,2)
        return max(0, (self.file.tell()-PAGE_SIZE + PAGE_SIZE-1)//PAGE_SIZE)
    def close(self): self.file.close()
