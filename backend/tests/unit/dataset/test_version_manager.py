"""
Unit tests for src.core.ai_orchestrator.dataset.version_manager.

Only ContentHashVersioner is tested here -- DVCVersioner shells out to a
real `dvc`/`git` CLI and is not exercised without that tooling installed,
consistent with how the S3 client and AI adapters are handled.
"""

from src.core.ai_orchestrator.dataset.version_manager import ContentHashVersioner


def test_snapshot_is_deterministic_for_the_same_sample_set():
    versioner = ContentHashVersioner()

    snapshot1 = versioner.snapshot(["a", "b", "c"])
    snapshot2 = versioner.snapshot(["a", "b", "c"])

    assert snapshot1.signature == snapshot2.signature


def test_snapshot_is_order_independent():
    versioner = ContentHashVersioner()

    snapshot1 = versioner.snapshot(["a", "b", "c"])
    snapshot2 = versioner.snapshot(["c", "a", "b"])

    assert snapshot1.signature == snapshot2.signature


def test_snapshot_differs_for_different_sample_sets():
    versioner = ContentHashVersioner()

    snapshot1 = versioner.snapshot(["a", "b", "c"])
    snapshot2 = versioner.snapshot(["a", "b", "d"])

    assert snapshot1.signature != snapshot2.signature


def test_snapshot_records_sample_count_and_sorted_ids():
    versioner = ContentHashVersioner()

    snapshot = versioner.snapshot(["z", "a", "m"])

    assert snapshot.sample_count == 3
    assert snapshot.sample_ids == ("a", "m", "z")
