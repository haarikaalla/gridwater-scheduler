"""Bounded LRU model cache, isolated by tenant and exact model/version key."""
from collections import OrderedDict


class ModelCache:
    def __init__(self, capacity_gb):
        if capacity_gb < 0:
            raise ValueError('Negative cache capacity')
        self.capacity = capacity_gb
        self.items = OrderedDict()
        self.evictions = 0

    def contains(self, key, size):
        return key in self.items and self.items[key] == size

    def touch(self, key):
        if key in self.items:
            self.items.move_to_end(key)

    def insert(self, key, size):
        if size < 0:
            raise ValueError('Negative object size')
        self.items.pop(key, None)
        if size > self.capacity:
            return False
        while self.items and sum(self.items.values()) + size > self.capacity:
            self.items.popitem(last=False)
            self.evictions += 1
        self.items[key] = size
        return True

    def invalidate(self, key):
        self.items.pop(key, None)
