"""
The Hybrid Model Registry.

Per Prompt 06 (1.3.B): a strict, version-controlled registry of every model
— pretrained or custom — with the metadata needed to select, audit, and
roll back models without touching application code. This is an in-memory
registry backed by a YAML config file (`config/ai_models.yaml`) for
Phase 7's scope; nothing here prevents swapping the backing store for a
database table later (see module README's Future Extension Points) — the
`ModelRegistry` interface would stay identical.
"""

import os
from pathlib import Path
from string import Template

import yaml

from src.core.ai_orchestrator.abstractions import (
    AIModel,
    ModelMetadata,
    ModelSource,
    ModelStatus,
    TaskType,
)
from src.core.ai_orchestrator.exceptions import ModelNotFoundError


class ModelRegistry:
    """In-memory registry of model metadata and their live adapter instances.

    Two related but distinct things are tracked per model:
    - `ModelMetadata` (architecture, benchmarks, license, status, ...) — pure data.
    - The live `AIModel` adapter instance, registered separately via
      `register_adapter` once the adapter is constructed (adapters may need
      settings/DI that the registry itself shouldn't know about).
    """

    def __init__(self) -> None:
        self._metadata: dict[str, ModelMetadata] = {}
        self._adapters: dict[str, AIModel] = {}

    def register_metadata(self, metadata: ModelMetadata) -> None:
        """Registers (or overwrites) a model version's metadata.

        Args:
            metadata: The model version's registry metadata.
        """
        self._metadata[metadata.registry_key] = metadata

    def register_adapter(self, registry_key: str, adapter: AIModel) -> None:
        """Associates a live adapter instance with an already-registered metadata entry.

        Args:
            registry_key: The `ModelMetadata.registry_key` this adapter implements.
            adapter: The constructed, ready-to-use adapter instance.

        Raises:
            ModelNotFoundError: If no metadata was registered for this key first.
        """
        if registry_key not in self._metadata:
            raise ModelNotFoundError(f"cannot register adapter for unknown key '{registry_key}'")
        self._adapters[registry_key] = adapter

    def get_metadata(self, registry_key: str) -> ModelMetadata:
        """Fetches metadata by registry key.

        Raises:
            ModelNotFoundError: If no such key is registered.
        """
        try:
            return self._metadata[registry_key]
        except KeyError as exc:
            raise ModelNotFoundError(f"unknown registry key '{registry_key}'") from exc

    def get_adapter(self, registry_key: str) -> AIModel:
        """Fetches the live adapter instance by registry key.

        Raises:
            ModelNotFoundError: If no adapter is registered for this key
                (metadata may exist without a live adapter, e.g. a
                retired model kept for audit history).
        """
        try:
            return self._adapters[registry_key]
        except KeyError as exc:
            raise ModelNotFoundError(f"no live adapter registered for '{registry_key}'") from exc

    def get_champion(self, task_type: TaskType) -> ModelMetadata:
        """Returns the current champion model's metadata for a task.

        Raises:
            ModelNotFoundError: If no champion is registered for this task —
                a deliberately loud failure, since silently falling back to
                an arbitrary model would defeat the point of having a
                champion/challenger promotion process at all.
        """
        candidates = [
            m
            for m in self._metadata.values()
            if m.task_type == task_type and m.status == ModelStatus.CHAMPION
        ]
        if not candidates:
            raise ModelNotFoundError(f"no champion registered for task '{task_type.value}'")
        if len(candidates) > 1:
            # Registry integrity invariant: at most one champion per task.
            # Surfacing this loudly beats silently picking one, since it
            # means `promote()` was bypassed somewhere.
            raise ModelNotFoundError(
                f"registry integrity violation: {len(candidates)} champions found for "
                f"task '{task_type.value}', expected exactly 1"
            )
        return candidates[0]

    def list_challengers(self, task_type: TaskType) -> list[ModelMetadata]:
        """Returns all challenger-status models for a task, for promotion evaluation."""
        return [
            m
            for m in self._metadata.values()
            if m.task_type == task_type and m.status == ModelStatus.CHALLENGER
        ]

    def list_all(self, task_type: TaskType | None = None) -> list[ModelMetadata]:
        """Returns all registered model metadata, optionally filtered by task."""
        values = list(self._metadata.values())
        if task_type is not None:
            values = [m for m in values if m.task_type == task_type]
        return sorted(values, key=lambda m: (m.task_type.value, m.model_id, m.version))

    def promote(self, registry_key: str) -> None:
        """Promotes a challenger to champion, demoting the previous champion to retired.

        This is the only method that changes a model's status to CHAMPION —
        `promotion.py`'s `AutoPromotionService` calls this only after its
        statistical significance check passes, never as a direct registry
        operation from application code.

        Args:
            registry_key: The challenger's registry key to promote.

        Raises:
            ModelNotFoundError: If the key doesn't exist.
        """
        challenger = self.get_metadata(registry_key)

        try:
            previous_champion = self.get_champion(challenger.task_type)
        except ModelNotFoundError:
            previous_champion = None

        if previous_champion is not None:
            self._metadata[previous_champion.registry_key] = _with_status(
                previous_champion, ModelStatus.RETIRED
            )

        self._metadata[registry_key] = _with_status(challenger, ModelStatus.CHAMPION)

    def load_from_yaml(self, config_path: str | Path) -> None:
        """Loads model metadata from a YAML registry file.

        Per Prompt 06 (1.4, "Configurability") and (1.3.A), weight
        locations are never hardcoded — any `${VAR}` placeholder in the
        YAML's `weights_uri` field is substituted from the environment at
        load time, so the same registry file works unchanged across local,
        staging, and production (only the environment differs).

        Args:
            config_path: Path to the YAML registry file.
        """
        with open(config_path) as f:
            raw = yaml.safe_load(f)

        for entry in raw.get("models", []):
            weights_uri = Template(entry["weights_uri"]).safe_substitute(os.environ)
            metadata = ModelMetadata(
                model_id=entry["model_id"],
                version=entry["version"],
                task_type=TaskType(entry["task_type"]),
                source=ModelSource(entry["source"]),
                architecture=entry["architecture"],
                weights_uri=weights_uri,
                dataset_signature=entry.get("dataset_signature"),
                benchmarks=entry.get("benchmarks", {}),
                license=entry.get("license", "unspecified"),
                status=ModelStatus(entry.get("status", "experimental")),
            )
            self.register_metadata(metadata)


def _with_status(metadata: ModelMetadata, status: ModelStatus) -> ModelMetadata:
    """Returns a copy of `metadata` with a different status (metadata is immutable)."""
    return ModelMetadata(
        model_id=metadata.model_id,
        version=metadata.version,
        task_type=metadata.task_type,
        source=metadata.source,
        architecture=metadata.architecture,
        weights_uri=metadata.weights_uri,
        dataset_signature=metadata.dataset_signature,
        benchmarks=metadata.benchmarks,
        license=metadata.license,
        status=status,
        registered_at=metadata.registered_at,
    )


_global_registry: ModelRegistry | None = None


def get_model_registry() -> ModelRegistry:
    """Returns the process-wide ModelRegistry singleton, creating it on first use."""
    global _global_registry
    if _global_registry is None:
        _global_registry = ModelRegistry()
    return _global_registry
