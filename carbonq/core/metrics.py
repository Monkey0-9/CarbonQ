"""
CarbonQ Central Operational Metrics & SLO Telemetry
Provides thread-safe collection of API latencies, availability,
OOD detection events, replay consistency, and data quality metrics.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    pass


class OperationalMetricsCollector:
    """Thread-safe telemetry collector for CarbonQ enterprise operations."""

    def __init__(self, max_samples: int = 2000) -> None:
        self._lock = threading.Lock()
        self._start_time = time.time()
        self._latencies: deque[float] = deque(maxlen=max_samples)
        self._total_requests: int = 0
        self._server_errors: int = 0
        self._ood_detections: int = 0
        self._replay_total: int = 0
        self._replay_matches: int = 0
        self._invariant_violations: int = 0
        self._blocked_assistant_outputs: int = 0

    def record_calculation_latency(self, latency_ms: float) -> None:
        with self._lock:
            self._latencies.append(float(latency_ms))

    def record_request(self, status_code: int) -> None:
        with self._lock:
            self._total_requests += 1
            if status_code >= 500:
                self._server_errors += 1

    def record_ood_event(self, ood_status: str) -> None:
        if ood_status and ood_status != "IN_DISTRIBUTION":
            with self._lock:
                self._ood_detections += 1

    def record_replay(self, is_exact_match: bool) -> None:
        with self._lock:
            self._replay_total += 1
            if is_exact_match:
                self._replay_matches += 1

    def record_invariant_violation(self) -> None:
        with self._lock:
            self._invariant_violations += 1

    def record_assistant_block(self) -> None:
        with self._lock:
            self._blocked_assistant_outputs += 1

    def get_latency_percentiles(self) -> tuple[float, float, float]:
        """Calculates (P50, P95, P99) latency in ms. Returns (0.0, 0.0, 0.0) if unmeasured."""
        with self._lock:
            if not self._latencies:
                return (0.0, 0.0, 0.0)
            arr = np.array(list(self._latencies), dtype=float)
            p50 = float(np.percentile(arr, 50))
            p95 = float(np.percentile(arr, 95))
            p99 = float(np.percentile(arr, 99))
            return (round(p50, 2), round(p95, 2), round(p99, 2))

    @property
    def latency_sample_count(self) -> int:
        with self._lock:
            return len(self._latencies)

    def get_api_availability(self) -> float:
        """Calculates availability percentage from total vs 5xx errors."""
        with self._lock:
            if self._total_requests == 0:
                return 100.0
            avail = ((self._total_requests - self._server_errors) / self._total_requests) * 100.0
            return round(max(0.0, min(100.0, avail)), 3)

    def get_replay_consistency(self) -> float:
        with self._lock:
            if self._replay_total == 0:
                return 100.0
            return round((self._replay_matches / self._replay_total) * 100.0, 2)

    @property
    def ood_detections_count(self) -> int:
        with self._lock:
            return self._ood_detections

    @property
    def invariant_violations_count(self) -> int:
        with self._lock:
            return self._invariant_violations

    @property
    def blocked_assistant_outputs_count(self) -> int:
        with self._lock:
            return self._blocked_assistant_outputs

    @property
    def uptime_hours(self) -> float:
        return round((time.time() - self._start_time) / 3600.0, 3)

    def reset(self) -> None:
        """Resets in-memory counters (for test isolation)."""
        with self._lock:
            self._latencies.clear()
            self._total_requests = 0
            self._server_errors = 0
            self._ood_detections = 0
            self._replay_total = 0
            self._replay_matches = 0
            self._invariant_violations = 0
            self._blocked_assistant_outputs = 0
            self._start_time = time.time()


# Global singleton collector
metrics_collector = OperationalMetricsCollector()
