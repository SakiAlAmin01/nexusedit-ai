"""
Dataset Catalog.

Per Prompt 06 Part 3 (3.5): three storage tiers (Bronze: raw/unverified,
Silver: auto-annotated awaiting review, Gold: verified ground truth), with
metadata tracking origin, annotation method, and usage frequency for every
entry. Stores only URI pointers, never image bytes, per 3.6's efficiency
mandate.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class DatasetTier(str, Enum):
    """The three-tier data quality ladder from Prompt 06 3.5."""

    BRONZE = "bronze"
    SILVER = "silver"
    GOLD = "gold"


class AnnotationMethod(str, Enum):
    """How an entry's annotation was produced, per Prompt 06 3.4's Data Cataloging."""

    MODEL_GENERATED = "model_generated"
    HUMAN_VERIFIED = "human_verified"
    UNANNOTATED = "unannotated"


@dataclass
class DatasetCatalogEntry:
    """One cataloged data point.

    Attributes:
        sample_id: Stable identifier for this sample.
        storage_uri: Pointer to the actual image bytes (S3/MinIO/local) --
            never the bytes themselves, per Prompt 06 3.6's efficiency mandate.
        tier: Current quality tier.
        origin_source: Where this sample came from (e.g. "user_upload", "web_scrape_batch_12").
        annotation_method: How (if at all) this sample has been annotated.
        dataset_signature: Which dataset version snapshot this entry belongs
            to, once included in one (see `version_manager.py`); None until then.
        usage_count: How many training epochs have used this sample --
            incremented by whatever training loop consumes it, not by this catalog itself.
        cataloged_at: When this entry was first added.
    """

    sample_id: str
    storage_uri: str
    tier: DatasetTier
    origin_source: str
    annotation_method: AnnotationMethod = AnnotationMethod.UNANNOTATED
    dataset_signature: str | None = None
    usage_count: int = 0
    cataloged_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def record_usage(self) -> None:
        """Increments this entry's usage count -- called once per training epoch it's included in."""
        self.usage_count += 1

    def promote_to(self, tier: DatasetTier, *, annotation_method: AnnotationMethod | None = None) -> None:
        """Moves this entry to a new tier (e.g. Silver -> Gold after human verification).

        Args:
            tier: The tier to promote (or demote) to.
            annotation_method: Optionally updates the annotation method at
                the same time (e.g. a human verifying a Silver entry
                updates both the tier and the method in one call).
        """
        self.tier = tier
        if annotation_method is not None:
            self.annotation_method = annotation_method


class DatasetCatalog:
    """In-memory catalog of dataset entries across all three tiers.

    Same pattern as `ModelRegistry`: an in-memory structure behind a clean
    interface, swappable for a real database table later without touching
    callers -- see the module README's Future Extension Points.
    """

    def __init__(self) -> None:
        self._entries: dict[str, DatasetCatalogEntry] = {}

    def add(self, entry: DatasetCatalogEntry) -> None:
        """Adds a new entry to the catalog."""
        self._entries[entry.sample_id] = entry

    def get(self, sample_id: str) -> DatasetCatalogEntry | None:
        """Fetches an entry by ID, or None if not cataloged."""
        return self._entries.get(sample_id)

    def list_by_tier(self, tier: DatasetTier) -> list[DatasetCatalogEntry]:
        """Returns every entry currently in the given tier."""
        return [e for e in self._entries.values() if e.tier == tier]

    def count_by_tier(self) -> dict[DatasetTier, int]:
        """Returns a count of entries per tier, useful for dashboards/reporting."""
        counts = {tier: 0 for tier in DatasetTier}
        for entry in self._entries.values():
            counts[entry.tier] += 1
        return counts

    def least_used_gold_entries(self, *, limit: int) -> list[DatasetCatalogEntry]:
        """Returns the Gold entries with the lowest usage_count.

        Useful for balancing training batches so a handful of Gold samples
        don't get massively over-represented relative to the rest of the
        Gold set purely because they were cataloged first.

        Args:
            limit: Maximum number of entries to return.

        Returns:
            Up to `limit` Gold-tier entries, sorted by usage_count ascending.
        """
        gold = self.list_by_tier(DatasetTier.GOLD)
        gold.sort(key=lambda e: e.usage_count)
        return gold[:limit]
