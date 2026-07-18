# Dataset Lifecycle (`core/ai_orchestrator/dataset`)

## Module Purpose

Implements Prompt 06 Part 3's Autonomous Data Factory: sanitizing raw
uploads, auto-annotating them via foundation models acting as "teachers,"
routing by confidence through an active-learning selector, and cataloging
everything through a Bronze/Silver/Gold tier system with reproducible
dataset versioning. This is what `training_orchestrator.py`'s
`DatasetQualityGate` (Phase 7 foundation, built earlier) feeds from once
real training data exists.

## What's Real vs. What's a Contract

Same honesty framing as the parent module's README:

| Component | Status |
|---|---|
| `SanitizationEngine` (blur detection, perceptual hashing) | **Real, executed, verified against generated test images in this sandbox.** Classical image processing (Laplacian variance, average-hash) -- no GPU needed, so unlike the adapters, this was actually run, not just written. |
| `ActiveLearningSelector`, `DatasetCatalog` | **Real, fully implemented and tested.** Pure Python logic and in-memory data structures -- same category as the AI Orchestrator's registry/promotion logic. |
| `ContentHashVersioner` | **Real, executed, verified.** A dependency-free default dataset versioner -- deterministic, order-independent content hashing. |
| `AnnotationService` | **Real orchestration code**, verified end-to-end against a fake teacher model. Against a *real* teacher (SAM 2, Grounding DINO), it's exactly as GPU-blocked as those adapters are elsewhere in this codebase. |
| `PrivacyScrubber` | **An honest no-op by default.** Real PII redaction needs a face/plate detector -- the interface exists and is wired in, but `NoOpPrivacyScrubber` is what actually runs until a `GroundingDinoPrivacyScrubber` (or similar) is implemented in Phase 7. |
| `DVCVersioner` | **Real, correct integration code** against DVC's documented CLI. Not executed here (no `dvc`/git repo in this sandbox) -- an alternative Strategy to `ContentHashVersioner`, not required for the default path to work. |

## Internal Architecture

```
dataset/
├── sanitization.py         SanitizationEngine (blur, perceptual hash, dedup) + PrivacyScrubber interface
├── active_learning.py       ActiveLearningSelector (confidence-based Gold/Silver/HITL routing)
├── catalog.py                DatasetTier, DatasetCatalogEntry, DatasetCatalog
├── annotation_service.py    AnnotationService (teacher-student auto-labeling)
└── version_manager.py        DatasetVersioner interface, ContentHashVersioner (default), DVCVersioner (alternative)

infrastructure/storage/local_client.py   LocalObjectStorageClient (completes the Local/S3/GCS storage swap)
```

## Dependencies

- `numpy`, `Pillow` -- sanitization's blur detection and perceptual hashing. Both genuinely lightweight, no GPU.
- `AIModel` (from the parent AI Orchestrator) -- `AnnotationService`'s teacher is any registered adapter.
- Standard library only for `catalog.py`, `active_learning.py`, `version_manager.py`'s default path.

## Configuration

No new environment variables -- `SanitizationConfig`, `ActiveLearningConfig`
are passed directly to their respective classes by whichever caller
constructs them (a future ingestion pipeline endpoint, once Phase 7 wires
one up), following the same "config as constructor args, not global state"
pattern as `CircuitBreakerConfig`.

## Internal Workflow

1. A raw upload lands in Bronze (via whatever ingestion path Phase 7
   builds -- not yet wired to a real endpoint; this module provides the
   pieces, not the trigger).
2. `SanitizationEngine.check()` rejects blurry/low-res images and flags
   duplicates via `is_duplicate_of()`.
3. Survivors go through `AnnotationService.annotate()`, which runs a
   teacher model and uses `ActiveLearningSelector` to route: high
   confidence -> Gold (auto-accepted), low confidence -> Silver pending
   human review, in between -> Silver.
4. Whenever `TrainingOrchestrator` (parent module) needs a training set,
   it queries `DatasetCatalog` for Gold entries and calls a
   `DatasetVersioner.snapshot()` to pin the exact sample set as a
   reproducible `dataset_signature`.

## Security Considerations

- **PII scrubbing is not yet real.** `NoOpPrivacyScrubber` is the active
  default -- do not treat this module as providing privacy protection until
  a real scrubber is wired in. This is stated plainly in the code and here
  again because it's the kind of gap that's easy to assume is handled
  simply because the interface exists.
- **Path traversal**: `LocalObjectStorageClient` rejects any key that
  resolves outside its configured base path -- relevant since dataset
  tooling often deals with less-trusted input paths than the main app's
  user-facing uploads.

## Common Errors & Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Every image flagged as a near-duplicate of every other | `hamming_distance_duplicate_threshold` set too high, or images are genuinely near-identical (e.g. a solid-color test set) | Lower the threshold; average-hash is intentionally tolerant of small changes, not designed to distinguish subtle variations of very low-detail images |
| `AnnotationService.annotate()` raises `ModelInferenceError` | The teacher model is a real adapter without GPU/weights in this environment | Expected -- use a `FakeAIModel` for testing, a real adapter only once Phase 7 has GPU infra |

## Future Extension Points

- **Real `GroundingDinoPrivacyScrubber`**: implement `PrivacyScrubber` using
  `GroundingDinoAdapter` with a "face. license plate." prompt, once
  adapters run for real (Phase 7).
- **Persisting `DatasetCatalog` to a database** instead of in-memory, once
  dataset size and multi-process access patterns need it -- same evolution
  path as `ModelRegistry`.
- **Event-driven triggering** (Prompt 06 3.5): wiring `SanitizationEngine`
  + `AnnotationService` to fire automatically on upload via a Redis
  queue/webhook, once Phase 4's queue infrastructure exists.
