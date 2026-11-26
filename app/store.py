"""JSON-file store. Small and good enough for a single-machine prototype."""
import json
import os
import threading


class Store:
    def __init__(self, path, seed):
        self.path = path
        self.lock = threading.RLock()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path):
            with open(path) as f:
                self.db = json.load(f)
        else:
            self.db = seed()
            self.save()
        self._seed = seed

    def save(self):
        with self.lock:
            tmp = self.path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.db, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)

    def reset(self):
        with self.lock:
            self.db = self._seed()
            self.save()
