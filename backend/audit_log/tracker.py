from abc import ABC, abstractmethod
from collections import Counter, defaultdict, namedtuple

LogEntry = namedtuple("LogEntry", ["ip_address", "endpoint", "status_code"])

class ILogTracker(ABC):
    @abstractmethod
    def record_log(self, entry: LogEntry): ...
    @abstractmethod
    def get_frequency_by_status(self): ...

class MemoryLogTracker(ILogTracker):
    def __init__(self):
        self.freq = Counter({200: 0, 404: 0, 500: 0})
        self.endpoints = defaultdict(list)
        self.ips = set(); self.total = 0
    def record_log(self, entry: LogEntry):
        self.total += 1; self.freq[entry.status_code] += 1
        self.endpoints[entry.status_code].append(entry.endpoint); self.ips.add(entry.ip_address)
    def get_frequency_by_status(self): return dict(self.freq)
    def summary(self):
        return {"total": self.total, "by_status": self.get_frequency_by_status(),
                "endpoints": {k: v[-10:] for k, v in self.endpoints.items()}, "unique_ips": len(self.ips)}

tracker = MemoryLogTracker()
