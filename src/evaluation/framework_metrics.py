"""Measured CPU counters and explicitly labelled query-work proxies."""
from __future__ import annotations
from dataclasses import dataclass
import os
import psutil
from src.adapters.storage.vector_store import NumpyVectorStore


class WorkVectorStore(NumpyVectorStore):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.reset_work()

    def reset_work(self):
        self.work = {"dense_vectors_scored": 0, "dense_scoring_macs": 0}

    def search(self, query_vector, **kwargs):
        if kwargs.get("limit", 5) > 0:
            self.work["dense_vectors_scored"] += len(self._documents)
            self.work["dense_scoring_macs"] += len(self._documents) * len(query_vector)
        return super().search(query_vector, **kwargs)

    def score_ids(self, query_vector, document_ids):
        ids = list(dict.fromkeys(document_ids))
        count = sum(i in self._positions for i in ids)
        self.work["dense_vectors_scored"] += count
        self.work["dense_scoring_macs"] += count * len(query_vector)
        return super().score_ids(query_vector, ids)


class QueryCPUCounter:
    """CPU core-seconds for this driver and the local Ollama process tree.

    Does not measure GPU FLOPs, GPU kernel time or energy. Snapshots happen
    outside wall-clock query timing; process-time resolution can be coarse.
    """
    def __init__(self):
        self.driver = psutil.Process(os.getpid())
        servers = []
        for process in psutil.process_iter(["name", "cmdline"]):
            try:
                if (process.info["name"] or "").lower() == "ollama.exe" and "serve" in (process.info["cmdline"] or []):
                    servers.append(process)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        if len(servers) != 1:
            raise RuntimeError(f"Expected exactly one local Ollama server; found {len(servers)}")
        self.server = servers[0]

    def snapshot(self):
        processes = [self.driver, self.server, *self.server.children(recursive=True)]
        values = {}
        for process in processes:
            try:
                cpu = process.cpu_times()
                values[(process.pid, process.create_time())] = cpu.user + cpu.system
            except psutil.NoSuchProcess:
                continue
        return values

    @staticmethod
    def difference(before, after):
        vanished = set(before) - set(after)
        seconds = sum(max(0.0, value - before.get(key, 0.0)) for key, value in after.items())
        return {"cpu_core_seconds": seconds, "cpu_counter_stable": not bool(vanished),
                "new_processes": len(set(after) - set(before))}


def retention(optimized: float, baseline: float) -> float | None:
    """A zero baseline does not establish meaningful relative retention."""
    return optimized / baseline if baseline > 0 else None