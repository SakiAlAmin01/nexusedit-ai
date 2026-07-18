"""
AI orchestrator composition root.

Builds the process-wide `ModelRegistry` and `InferenceRouter` singletons,
loading the registry from `config/ai_models.yaml` on first use.

`get_ai_registry()` is the single entry point that guarantees the YAML has
been loaded -- every other consumer (the diagnostics API, `get_inference_router()`,
the app's startup lifespan) goes through it, so "was the registry populated
yet" never depends on call order or on the ASGI lifespan having actually run
(which it may not, e.g. under some test client configurations).
"""

from pathlib import Path

from src.config.settings import get_settings
from src.core.ai_orchestrator.abstractions import ModelStatus, TaskType
from src.core.ai_orchestrator.adapters.passthrough_fallback_adapter import (
    PassthroughFallbackAdapter,
    build_passthrough_metadata,
)
from src.core.ai_orchestrator.adapters.rmbg_adapter import RmbgAdapter
from src.core.ai_orchestrator.circuit_breaker import CircuitBreaker, CircuitBreakerConfig
from src.core.ai_orchestrator.decision_engine import DecisionEngine, PolicyRegistry
from src.core.ai_orchestrator.registry import ModelRegistry, get_model_registry
from src.core.ai_orchestrator.router import InferenceRouter
from src.core.ai_orchestrator.warm_pool import ModelResidencyManager

_router: InferenceRouter | None = None
_registry_loaded = False
_policy_registry: PolicyRegistry | None = None


def get_ai_registry() -> ModelRegistry:
    """Returns the process-wide ModelRegistry, guaranteed to be YAML-loaded.

    Safe to call repeatedly and from multiple entry points -- loading is
    idempotent and only happens once per process.
    """
    global _registry_loaded
    registry = get_model_registry()
    if not _registry_loaded:
        settings = get_settings()
        config_path = Path(settings.ai_model_registry_path)
        if config_path.exists():
            registry.load_from_yaml(config_path)
        _registry_loaded = True
    return registry


def get_policy_registry() -> PolicyRegistry:
    """Returns the process-wide PolicyRegistry, guaranteed to be YAML-loaded."""
    global _policy_registry
    if _policy_registry is None:
        registry = PolicyRegistry()
        settings = get_settings()
        config_path = Path(settings.ai_policy_registry_path)
        if config_path.exists():
            registry.load_from_yaml(config_path)
        _policy_registry = registry
    return _policy_registry


def get_inference_router() -> InferenceRouter:
    """Returns the process-wide InferenceRouter, building it on first use.

    Per `core/ai_orchestrator/README.md`'s Security & Reliability
    Considerations, every task that reaches real users should have a
    circuit breaker registered rather than relying on the router's bare
    direct-champion default. Phase 3 makes `background_removal` the first
    such task; wire additional tasks here as their use cases go live.
    """
    global _router
    if _router is None:
        registry = get_ai_registry()
        decision_engine = DecisionEngine(registry, get_policy_registry())
        residency_manager = ModelResidencyManager()
        router = InferenceRouter(registry, decision_engine, residency_manager)
        _wire_background_removal_circuit_breaker(registry, router)
        _router = router
    return _router


def _wire_background_removal_circuit_breaker(registry: ModelRegistry, router: InferenceRouter) -> None:
    """Registers RMBG-2.0 (primary) + a passthrough fallback for background removal.

    No second production-grade background-removal model is registered yet
    (see `config/ai_models.yaml`), so the fallback is an explicit
    degraded-mode responder rather than a fabricated "equally good"
    alternative -- see `passthrough_fallback_adapter.py`'s module docstring.
    """
    champion_meta = registry.get_champion(TaskType.BACKGROUND_REMOVAL)
    if champion_meta.status != ModelStatus.CHAMPION:
        return  # defensive: get_champion already guarantees this, kept explicit for clarity

    primary = RmbgAdapter(champion_meta)

    fallback_meta = build_passthrough_metadata(TaskType.BACKGROUND_REMOVAL)
    registry.register_metadata(fallback_meta)
    fallback = PassthroughFallbackAdapter(fallback_meta)
    registry.register_adapter(fallback_meta.registry_key, fallback)

    breaker = CircuitBreaker(primary, fallback, CircuitBreakerConfig())
    router.register_circuit_breaker(TaskType.BACKGROUND_REMOVAL, breaker)
    # Policy-driven routing needs its own candidate list even when there's
    # only one real candidate today -- this is what a second background-
    # removal model (a custom fine-tune, or a newer foundation release)
    # plugs into later without any router/bootstrap code changing.
    router.register_policy_candidates(TaskType.BACKGROUND_REMOVAL, [champion_meta.registry_key])
