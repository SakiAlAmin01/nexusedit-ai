"""
Unit tests for src.core.ai_orchestrator.dataset.catalog.
"""

from src.core.ai_orchestrator.dataset.catalog import (
    AnnotationMethod,
    DatasetCatalog,
    DatasetCatalogEntry,
    DatasetTier,
)


def _entry(sample_id: str, tier: DatasetTier) -> DatasetCatalogEntry:
    return DatasetCatalogEntry(
        sample_id=sample_id, storage_uri=f"s3://bucket/{sample_id}", tier=tier, origin_source="test"
    )


def test_add_and_get():
    catalog = DatasetCatalog()
    entry = _entry("s1", DatasetTier.BRONZE)

    catalog.add(entry)

    assert catalog.get("s1") is entry


def test_get_returns_none_for_unknown_sample():
    catalog = DatasetCatalog()

    assert catalog.get("nonexistent") is None


def test_list_by_tier_filters_correctly():
    catalog = DatasetCatalog()
    catalog.add(_entry("bronze-1", DatasetTier.BRONZE))
    catalog.add(_entry("gold-1", DatasetTier.GOLD))
    catalog.add(_entry("gold-2", DatasetTier.GOLD))

    gold_entries = catalog.list_by_tier(DatasetTier.GOLD)

    assert {e.sample_id for e in gold_entries} == {"gold-1", "gold-2"}


def test_count_by_tier():
    catalog = DatasetCatalog()
    catalog.add(_entry("b1", DatasetTier.BRONZE))
    catalog.add(_entry("s1", DatasetTier.SILVER))
    catalog.add(_entry("s2", DatasetTier.SILVER))
    catalog.add(_entry("g1", DatasetTier.GOLD))

    counts = catalog.count_by_tier()

    assert counts[DatasetTier.BRONZE] == 1
    assert counts[DatasetTier.SILVER] == 2
    assert counts[DatasetTier.GOLD] == 1


def test_promote_to_updates_tier_and_annotation_method():
    entry = _entry("s1", DatasetTier.SILVER)

    entry.promote_to(DatasetTier.GOLD, annotation_method=AnnotationMethod.HUMAN_VERIFIED)

    assert entry.tier == DatasetTier.GOLD
    assert entry.annotation_method == AnnotationMethod.HUMAN_VERIFIED


def test_record_usage_increments_count():
    entry = _entry("s1", DatasetTier.GOLD)

    entry.record_usage()
    entry.record_usage()

    assert entry.usage_count == 2


def test_least_used_gold_entries_orders_ascending_and_respects_limit():
    catalog = DatasetCatalog()
    e1, e2, e3 = _entry("e1", DatasetTier.GOLD), _entry("e2", DatasetTier.GOLD), _entry("e3", DatasetTier.GOLD)
    e1.usage_count = 5
    e2.usage_count = 1
    e3.usage_count = 3
    catalog.add(e1)
    catalog.add(e2)
    catalog.add(e3)

    least_used = catalog.least_used_gold_entries(limit=2)

    assert [e.sample_id for e in least_used] == ["e2", "e3"]
