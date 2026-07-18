"""
Model residency (warm-up) manager.

Per Prompt 06 Part 2 (2.3, "Warm-Up Logic"): keep high-frequency models
loaded in GPU VRAM and offload low-frequency ones to persistent storage.
The *decision* of which models are "hot" vs "cold" is real, pure logic,
fully testable without a GPU. The actual VRAM load/unload action is
adapter-level (`LazyLoadedAdapter._ensure_loaded`/an eviction hook this
manager calls) and depends on real GPU infrastructure that doesn't exist
in this environment yet -- see the module README.
"""

import time
from dataclasses import dataclass, field


@dataclass
class UsageWindow:
    """Tracks recent invocation timestamps for one model, for frequency scoring."""

    call_timestamps: list[float] = field(default_factory=list)

    def record_call(self, now: float) -> None:
        self.call_timestamps.append(now)

    def calls_within(self, now: float, window_seconds: float) -> int:
        cutoff = now - window_seconds
        return sum(1 for t in self.call_timestamps if t >= cutoff)

    def prune_older_than(self, now: float, retention_seconds: float) -> None:
        """Drops timestamps older than `retention_seconds`, so this doesn't grow unbounded."""
        cutoff = now - retention_seconds
        self.call_timestamps = [t for t in self.call_timestamps if t >= cutoff]


@dataclass(frozen=True, slots=True)
class ResidencyPolicy:
    """Attributes:
    hot_threshold_calls: Minimum calls within `window_seconds` to be
        considered "hot" (keep warm).
    window_seconds: The rolling window frequency is measured over.
    retention_seconds: How long call timestamps are kept before pruning
        (must be >= window_seconds).
    """

    hot_threshold_calls: int = 5
    window_seconds: float = 300.0  # 5 minutes
    retention_seconds: float = 3600.0  # 1 hour


class ModelResidencyManager:
    """Decides which registered models should be kept warm based on recent call frequency.

    Usage: call `record_invocation(registry_key)` every time a model
    actually serves a request (the Router/DecisionEngine's job to call
    this, not this class's), then periodically call `hot_models()` /
    `cold_models()` to decide what to keep loaded vs. evict. Wiring the
    actual eviction action (unloading a real PyTorch model from VRAM) is a
    Phase 7 concern once adapters manage real GPU memory; this class's
    contract doesn't change when that lands.
    """

    def __init__(self, policy: ResidencyPolicy | None = None) -> None:
        self._policy = policy or ResidencyPolicy()
        self._usage: dict[str, UsageWindow] = {}

    def record_invocation(self, registry_key: str, *, now: float | None = None) -> None:
        """Records that a model was just invoked.

        Args:
            registry_key: Which model was called.
            now: Injectable timestamp for tests; defaults to `time.time()`.
        """
        timestamp = now if now is not None else time.time()
        window = self._usage.setdefault(registry_key, UsageWindow())
        window.record_call(timestamp)
        window.prune_older_than(timestamp, self._policy.retention_seconds)

    def is_hot(self, registry_key: str, *, now: float | None = None) -> bool:
        """Returns whether a model has been called often enough recently to stay warm.

        Args:
            registry_key: Which model to check.
            now: Injectable timestamp for tests; defaults to `time.time()`.

        Returns:
            True if this model's call count within the policy window meets
            the hot threshold. A model with no recorded calls is never hot.
        """
        timestamp = now if now is not None else time.time()
        window = self._usage.get(registry_key)
        if window is None:
            return False
        return window.calls_within(timestamp, self._policy.window_seconds) >= self._policy.hot_threshold_calls

    def hot_models(self, *, now: float | None = None) -> list[str]:
        """Returns every tracked model currently considered hot."""
        return [key for key in self._usage if self.is_hot(key, now=now)]

    def cold_models(self, *, now: float | None = None) -> list[str]:
        """Returns every tracked model currently considered cold (candidates for eviction)."""
        return [key for key in self._usage if not self.is_hot(key, now=now)]
