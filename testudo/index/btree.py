"""A small page-backed B+ Tree with insertion, deletion and rebalancing.

Internal separators follow the convention: keys[i] is the minimum key in
children[i + 1]. Leaf pages are linked in key order for range iteration.
"""
from bisect import bisect_left, bisect_right


class BPlusTree:
    def __init__(self, pages, root=None, max_keys=12):
        if max_keys < 3:
            raise ValueError("max_keys must be at least 3")
        self.pages = pages
        self.max_keys = max_keys
        self.min_leaf_keys = (max_keys + 1) // 2
        self.min_internal_children = (max_keys + 2) // 2
        self.root = (
            pages.allocate({"leaf": True, "keys": [], "values": [], "next": None})
            if root is None else root
        )

    def _node(self, pid):
        node = self.pages.read(pid)
        if node is None:
            raise RuntimeError(f"B+ Tree references empty page {pid}")
        return node

    def _save(self, pid, node):
        self.pages.write(pid, node)

    def _find_leaf(self, key):
        pid = self.root
        path = []
        while not self._node(pid)["leaf"]:
            node = self._node(pid)
            path.append(pid)
            pid = node["children"][bisect_right(node["keys"], key)]
        return pid, path

    def get(self, key):
        pid, _ = self._find_leaf(key)
        leaf = self._node(pid)
        i = bisect_left(leaf["keys"], key)
        return leaf["values"][i] if i < len(leaf["keys"]) and leaf["keys"][i] == key else None

    def insert(self, key, value):
        pid, path = self._find_leaf(key)
        leaf = self._node(pid)
        i = bisect_left(leaf["keys"], key)
        if i < len(leaf["keys"]) and leaf["keys"][i] == key:
            leaf["values"][i] = value
            self._save(pid, leaf)
            return
        leaf["keys"].insert(i, key)
        leaf["values"].insert(i, value)
        if len(leaf["keys"]) <= self.max_keys:
            self._save(pid, leaf)
            self._refresh_ancestors(path)
            return

        mid = len(leaf["keys"]) // 2
        right = {
            "leaf": True,
            "keys": leaf["keys"][mid:],
            "values": leaf["values"][mid:],
            "next": leaf["next"],
        }
        leaf["keys"] = leaf["keys"][:mid]
        leaf["values"] = leaf["values"][:mid]
        right_id = self.pages.allocate(right)
        leaf["next"] = right_id
        self._save(pid, leaf)
        self._propagate(path, right["keys"][0], pid, right_id)

    def _propagate(self, path, separator, left_id, right_id):
        while path:
            parent_id = path.pop()
            parent = self._node(parent_id)
            child_pos = parent["children"].index(left_id)
            parent["keys"].insert(child_pos, separator)
            parent["children"].insert(child_pos + 1, right_id)
            if len(parent["keys"]) <= self.max_keys:
                self._rebuild_keys(parent_id, parent)
                self._save(parent_id, parent)
                self._refresh_ancestors(path)
                return

            mid = len(parent["keys"]) // 2
            right_node = {
                "leaf": False,
                "keys": parent["keys"][mid + 1:],
                "children": parent["children"][mid + 1:],
            }
            parent["keys"] = parent["keys"][:mid]
            parent["children"] = parent["children"][:mid + 1]
            right_page = self.pages.allocate(right_node)
            self._rebuild_keys(parent_id, parent)
            self._rebuild_keys(right_page, right_node)
            self._save(parent_id, parent)
            self._save(right_page, right_node)
            separator = self._subtree_min(right_node["children"][0])
            left_id, right_id = parent_id, right_page

        self.root = self.pages.allocate({"leaf": False, "keys": [separator], "children": [left_id, right_id]})

    def _subtree_min(self, pid):
        node = self._node(pid)
        while not node["leaf"]:
            pid = node["children"][0]
            node = self._node(pid)
        if not node["keys"]:
            raise RuntimeError("cannot derive separator from empty subtree")
        return node["keys"][0]

    def _rebuild_keys(self, pid, node):
        if not node["leaf"]:
            node["keys"] = [self._subtree_min(child) for child in node["children"][1:]]

    def _refresh_ancestors(self, path):
        for parent_id in reversed(path):
            parent = self._node(parent_id)
            self._rebuild_keys(parent_id, parent)
            self._save(parent_id, parent)

    def delete(self, key):
        """Delete key; return True if present, otherwise False."""
        leaf_id, path = self._find_leaf(key)
        leaf = self._node(leaf_id)
        pos = bisect_left(leaf["keys"], key)
        if pos == len(leaf["keys"]) or leaf["keys"][pos] != key:
            return False
        leaf["keys"].pop(pos)
        leaf["values"].pop(pos)
        self._save(leaf_id, leaf)

        if leaf_id == self.root:
            return True
        if len(leaf["keys"]) >= self.min_leaf_keys:
            self._refresh_ancestors(path)
            return True

        child_id = leaf_id
        while path:
            parent_id = path.pop()
            parent = self._node(parent_id)
            child_pos = parent["children"].index(child_id)
            child = self._node(child_id)

            if child["leaf"]:
                min_occupancy = self.min_leaf_keys
                child_count = len(child["keys"])
            else:
                min_occupancy = self.min_internal_children
                child_count = len(child["children"])

            if child_count >= min_occupancy:
                self._rebuild_keys(parent_id, parent)
                self._save(parent_id, parent)
                self._refresh_ancestors(path)
                return True

            left_id = parent["children"][child_pos - 1] if child_pos > 0 else None
            right_id = parent["children"][child_pos + 1] if child_pos + 1 < len(parent["children"]) else None
            left = self._node(left_id) if left_id is not None else None
            right = self._node(right_id) if right_id is not None else None

            # Prefer borrowing from the left sibling.
            if left is not None and self._occupancy(left) > min_occupancy:
                if child["leaf"]:
                    child["keys"].insert(0, left["keys"].pop())
                    child["values"].insert(0, left["values"].pop())
                else:
                    child["children"].insert(0, left["children"].pop())
                    self._rebuild_keys(left_id, left)
                    self._rebuild_keys(child_id, child)
                self._save(left_id, left)
                self._save(child_id, child)
                self._rebuild_keys(parent_id, parent)
                self._save(parent_id, parent)
                self._refresh_ancestors(path)
                return True

            # Otherwise borrow from the right sibling.
            if right is not None and self._occupancy(right) > min_occupancy:
                if child["leaf"]:
                    child["keys"].append(right["keys"].pop(0))
                    child["values"].append(right["values"].pop(0))
                else:
                    child["children"].append(right["children"].pop(0))
                    self._rebuild_keys(right_id, right)
                    self._rebuild_keys(child_id, child)
                self._save(right_id, right)
                self._save(child_id, child)
                self._rebuild_keys(parent_id, parent)
                self._save(parent_id, parent)
                self._refresh_ancestors(path)
                return True

            # Neither sibling can lend: merge with a sibling and continue upward.
            if left is not None:
                if child["leaf"]:
                    left["keys"].extend(child["keys"])
                    left["values"].extend(child["values"])
                    left["next"] = child["next"]
                else:
                    left["children"].extend(child["children"])
                    self._rebuild_keys(left_id, left)
                parent["children"].pop(child_pos)
                child_id = parent_id
                self._save(left_id, left)
            elif right is not None:
                if child["leaf"]:
                    child["keys"].extend(right["keys"])
                    child["values"].extend(right["values"])
                    child["next"] = right["next"]
                else:
                    child["children"].extend(right["children"])
                    self._rebuild_keys(child_id, child)
                parent["children"].pop(child_pos + 1)
                self._save(child_id, child)
                child_id = parent_id
            else:
                raise RuntimeError("underfull node has no sibling")

            self._rebuild_keys(parent_id, parent)
            self._save(parent_id, parent)

            if parent_id == self.root:
                if len(parent["children"]) == 1:
                    self.root = parent["children"][0]
                return True
            if len(parent["children"]) >= self.min_internal_children:
                self._refresh_ancestors(path)
                return True
            # Parent underflow: rebalance it against its own siblings.

        return True

    @staticmethod
    def _occupancy(node):
        return len(node["keys"]) if node["leaf"] else len(node["children"])

    def items(self):
        pid = self.root
        node = self._node(pid)
        while not node["leaf"]:
            pid = node["children"][0]
            node = self._node(pid)
        out = []
        while pid is not None:
            node = self._node(pid)
            out.extend(zip(node["keys"], node["values"]))
            pid = node["next"]
        return out
