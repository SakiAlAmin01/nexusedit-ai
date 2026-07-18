"""
Shared base class for foundation-model adapters.

Every concrete adapter in this package follows the same shape: lazily load
heavy ML dependencies and weights on first use (never at import time, so
importing `core.ai_orchestrator` doesn't require torch/diffusers/etc. to be
installed unless that specific adapter is actually instantiated), run the
underlying library's blocking call in a worker thread (these libraries are
synchronous and CPU/GPU-bound), and normalize the result into a
`PredictionResult`.
"""

import asyncio
import time
from abc import abstractmethod
from typing import Any

from src.core.ai_orchestrator.abstractions import AIModel, InferenceRequest, ModelMetadata, PredictionResult
from src.core.ai_orchestrator.exceptions import ModelInferenceError, ResourceExhaustionError
from src.logging.logger import get_logger

logger = get_logger(__name__)


def _is_resource_exhaustion(exc: Exception) -> bool:
    """Detects whether an exception represents GPU/resource exhaustion (e.g. CUDA OOM).

    Checks by class name rather than `isinstance(exc, torch.cuda.OutOfMemoryError)`
    so this module never needs to import torch — most of the codebase (the
    API process) never has torch installed at all, and adapters themselves
    only import it lazily inside `_load`/`_run_inference`, not at module scope.

    Args:
        exc: The exception caught during loading or inference.

    Returns:
        True if this looks like a resource-exhaustion error.
    """
    exception_type_name = type(exc).__name__
    if exception_type_name in ("OutOfMemoryError", "CudaError", "CUDAOutOfMemoryError"):
        return True
    message = str(exc).lower()
    return "out of memory" in message or "cuda oom" in message


class LazyLoadedAdapter(AIModel):
    """Base class handling lazy weight loading and sync-to-async bridging.

    Subclasses implement `_load()` (construct and return the underlying
    model/pipeline object, using `self.metadata.weights_uri` — itself
    environment-variable-driven per the registry, never hardcoded) and
    `_run_inference()` (the actual synchronous forward pass).
    """

    def __init__(self, metadata: ModelMetadata) -> None:
        """Initializes the adapter without loading any weights yet.

        Args:
            metadata: This model's registry metadata, including its
                environment-driven `weights_uri`.
        """
        self._metadata = metadata
        self._model: Any = None

    @property
    def metadata(self) -> ModelMetadata:
        return self._metadata

    @abstractmethod
    def _load(self) -> Any:
        """Loads and returns the underlying model/pipeline object.

        Called at most once per adapter instance (subsequent calls reuse
        the cached instance). Runs in a worker thread — safe to block here.

        Returns:
            The loaded model/pipeline object, in whatever form `_run_inference` expects.
        """
        raise NotImplementedError

    @abstractmethod
    def _run_inference(self, model: Any, request: InferenceRequest) -> tuple[Any, float]:
        """Runs one synchronous forward pass.

        Args:
            model: The object returned by `_load()`.
            request: The inference request.

        Returns:
            A tuple of (task-specific output, confidence score in [0, 1]).
        """
        raise NotImplementedError

    def _ensure_loaded(self) -> Any:
        """Loads the model on first call; returns the cached instance thereafter."""
        if self._model is None:
            logger.info(
                "model_loading",
                extra={
                    "extra_fields": {
                        "model_id": self._metadata.model_id,
                        "weights_uri": self._metadata.weights_uri,
                    }
                },
            )
            self._model = self._load()
        return self._model

    async def predict(self, request: InferenceRequest) -> PredictionResult:
        """Runs inference off the event loop and normalizes the result.

        Raises:
            ModelInferenceError: If loading or inference raises for any reason.
        """
        start = time.perf_counter()
        try:
            model = await asyncio.to_thread(self._ensure_loaded)
            output, confidence = await asyncio.to_thread(self._run_inference, model, request)
        except Exception as exc:
            if _is_resource_exhaustion(exc):
                raise ResourceExhaustionError(self._metadata.model_id, str(exc)) from exc
            raise ModelInferenceError(self._metadata.model_id, str(exc)) from exc

        latency_ms = (time.perf_counter() - start) * 1000
        return PredictionResult(
            output=output,
            confidence=confidence,
            latency_ms=latency_ms,
            model_id=self._metadata.model_id,
            model_version=self._metadata.version,
        )

    async def health_check(self) -> bool:
        """Verifies the model can be loaded, without running a full inference pass."""
        try:
            await asyncio.to_thread(self._ensure_loaded)
            return True
        except Exception:
            logger.warning(
                "model_health_check_failed",
                extra={"extra_fields": {"model_id": self._metadata.model_id}},
            )
            return False
