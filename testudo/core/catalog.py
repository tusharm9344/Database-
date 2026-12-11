import json, os
class Catalog:
    def __init__(self,path):
        self.path=path
        if os.path.exists(path):
            with open(path) as f: self.tables=json.load(f)
        else: self.tables={}
    def save(self):
        tmp=self.path+".tmp"
        with open(tmp,"w") as f: json.dump(self.tables,f,indent=2)
        os.replace(tmp,self.path)
