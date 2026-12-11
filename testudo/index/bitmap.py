"""Simple persistent-friendly bitmap index for low-cardinality columns."""
class BitmapIndex:
    def __init__(self): self.bitmaps = {}; self.row_ids = []
    def add(self, value, rid):
        if rid not in self.row_ids: self.row_ids.append(rid)
        self.bitmaps.setdefault(value, set()).add(rid)
    def remove(self, value, rid):
        bits=self.bitmaps.get(value)
        if bits is not None:
            bits.discard(rid)
            if not bits: self.bitmaps.pop(value, None)
        if not any(rid in b for b in self.bitmaps.values()):
            if rid in self.row_ids: self.row_ids.remove(rid)
    def equals(self, value): return set(self.bitmaps.get(value, set()))
    def and_values(self, a, b): return self.equals(a) & self.equals(b)
    def or_values(self, a, b): return self.equals(a) | self.equals(b)
    def not_value(self, value): return set(self.row_ids) - self.equals(value)
    def to_dict(self): return {"row_ids":self.row_ids,"bitmaps":{str(k):sorted(v) for k,v in self.bitmaps.items()}}
