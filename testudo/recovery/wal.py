import json, os, zlib

class WAL:
    # Simplified redo-only page-image WAL. Each record is independently checksummed.
    def __init__(self,path):
        self.path=path; self.f=open(path,"a+b")
    def append_page(self,pid,image):
        body=json.dumps({"pid":pid,"image":image.hex()}).encode()
        crc=zlib.crc32(body)
        self.f.write(len(body).to_bytes(4,"big")+crc.to_bytes(4,"big")+body)
        self.f.flush(); os.fsync(self.f.fileno())
    def records(self):
        self.f.flush(); self.f.seek(0); out=[]
        while True:
            h=self.f.read(8)
            if not h: break
            if len(h)!=8: break
            n=int.from_bytes(h[:4],"big"); crc=int.from_bytes(h[4:],"big")
            body=self.f.read(n)
            if len(body)!=n or zlib.crc32(body)!=crc: break
            out.append(json.loads(body))
        self.f.seek(0,2); return out
    def close(self): self.f.close()
