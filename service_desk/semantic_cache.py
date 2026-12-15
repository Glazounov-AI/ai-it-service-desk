"""Bounded process-local exact cache; no persistent user text or cross-session reuse."""
from collections import OrderedDict
import hashlib
import json
import time
from copy import deepcopy

class SemanticCache:
    def __init__(self, size, ttl):
        self.size, self.ttl = size, ttl
        self.entries = OrderedDict()

    def key(self, payload, session_id):
        if not session_id:
            return None
        return hashlib.sha256(json.dumps(['f8-p2-v1', session_id, payload], sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def get(self, key):
        item = self.entries.pop(key, None)
        if item is None or item[0] <= time.monotonic():
            return None
        self.entries[key] = item
        return deepcopy(item[1])

    def put(self, key, value):
        if key is None or not self.size:
            return
        self.entries.pop(key, None)
        self.entries[key] = (time.monotonic() + self.ttl, deepcopy(value))
        while len(self.entries) > self.size:
            self.entries.popitem(last=False)
