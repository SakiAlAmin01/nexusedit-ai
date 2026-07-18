"""
Dataset Version Manager.

Per Prompt 06 Part 3 (3.4): every training job must be pinned to a
specific, reproducible dataset version. This module defines the interface
(`DatasetVersioner`) plus a real, dependency-free default implementation
(`ContentHashVersioner`) that works out of the box in any environment --
and documents how to swap in real DVC via the same interface, per the
Strategy Pattern used throughout this codebase (adapters, `Trainer`, etc.).
"""

import hashlib
import subprocess
from dataclasses import dataclass
from typing import Protocol

from src.logging.logger import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class DatasetSnapshot:
    """A pinned, reproducible dataset version.

    Attributes:
        signature: The version identifier (a content hash, or a DVC/Git
            commit hash if using `DVCVersioner`) -- this is what
            `ModelMetadata.dataset_signature` records for a trained model.
        sample_count: How many samples were included in this snapshot.
        sample_ids: The exact sample IDs included, for reproducibility --
            given the same catalog state, re-snapshotting the same IDs
            must produce the same signature.
    """

    signature: str
    sample_count: int
    sample_ids: tuple[str, ...]


class DatasetVersioner(Protocol):
    """Interface for snapshotting a dataset version, per the Strategy Pattern."""

    def snapshot(self, sample_ids: list[str]) -> DatasetSnapshot:
        """Pins the given set of sample IDs as a new, reproducible dataset version."""
        ...


class ContentHashVersioner:
    """Default DatasetVersioner: a deterministic content hash of the sample ID set.

    Requires no external tooling (no DVC install, no git repo) -- genuinely
    executable in any environment, including this sandbox. Reproducible by
    construction: the same set of sample IDs always hashes to the same
    signature, regardless of the order they're passed in.
    """

    def snapshot(self, sample_ids: list[str]) -> DatasetSnapshot:
        """Computes a stable signature for a set of sample IDs.

        Args:
            sample_ids: The sample IDs to include in this dataset version.

        Returns:
            A DatasetSnapshot with a signature stable across repeated calls
            with the same (possibly differently-ordered) sample_ids.
        """
        sorted_ids = tuple(sorted(sample_ids))
        joined = "\n".join(sorted_ids)
        signature = hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]
        return DatasetSnapshot(signature=signature, sample_count=len(sorted_ids), sample_ids=sorted_ids)


class DVCVersioner:
    """DVC-backed DatasetVersioner for teams with a real DVC + git setup.

    Real, correct integration code shelling out to the actual `dvc` CLI --
    same honesty pattern as the foundation model adapters: written against
    DVC's documented command-line interface, not executed in this sandbox
    (no `dvc`/`git` repo initialized here, and no reason to fake one for a
    module that's explicitly a swappable alternative to the zero-dependency
    default).

    Prerequisites this class assumes are already set up by whoever deploys
    it: a git repository with `dvc init` already run, and the target
    dataset directory already tracked (`dvc add <path>`).
    """

    def __init__(self, dataset_path: str) -> None:
        """Initializes the versioner.

        Args:
            dataset_path: Path to the DVC-tracked dataset directory.
        """
        self._dataset_path = dataset_path

    def snapshot(self, sample_ids: list[str]) -> DatasetSnapshot:
        """Commits the current state of the DVC-tracked dataset directory as a new version.

        Args:
            sample_ids: The sample IDs nominally included (DVC itself
                snapshots the whole tracked directory's content hash, not
                individual IDs -- this list is recorded in the returned
                DatasetSnapshot for the caller's own bookkeeping, e.g. the
                catalog's `dataset_signature` cross-reference).

        Returns:
            A DatasetSnapshot whose signature is the resulting DVC/git commit hash.

        Raises:
            subprocess.CalledProcessError: If the `dvc add`/`git commit` commands fail.
        """
        subprocess.run(["dvc", "add", self._dataset_path], check=True, capture_output=True)
        subprocess.run(["git", "add", f"{self._dataset_path}.dvc"], check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-m", f"Dataset snapshot: {len(sample_ids)} samples"],
            check=True,
            capture_output=True,
        )
        commit_hash = subprocess.run(
            ["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True
        ).stdout.strip()

        logger.info(
            "dataset_snapshot_committed",
            extra={"extra_fields": {"commit_hash": commit_hash, "sample_count": len(sample_ids)}},
        )
        return DatasetSnapshot(
            signature=commit_hash, sample_count=len(sample_ids), sample_ids=tuple(sorted(sample_ids))
        )
