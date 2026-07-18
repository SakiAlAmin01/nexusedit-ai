# AI Orchestrator (`core/ai_orchestrator`)

> Per Prompt 06: "the Hybrid Architecture is the foundation of all future
> development." Any developer or autonomous agent picking up this project
> should read this file before touching AI-related code anywhere else.

## Module Purpose

Implements the Unified Hybrid AI Ecosystem from Prompt 06: a router that
selects between foundation (pretrained third-party) and custom (proprietary,
self-improving) models per task, a version-controlled registry of every
model regardless of origin, automatic failover when a model degrades, and
an autonomous champion/challenger promotion loop so a better-performing
model — custom or foundation — replaces the incumbent without a manual
deploy.

## Core Philosophy (read this before adding a model)

There is no special-cased code path for "the pretrained model" versus "our
model." Both implement `AIModel`. Both go through the same registry,
router, circuit breaker, and promotion logic. A new SDXL point release and
a freshly fine-tuned custom segmentation checkpoint are both, mechanically,
just "a challenger for some task_type" until they win a statistically
significant comparison against the current champion. This uniformity is
the entire point of the hybrid design — it's what makes "if a model works
better, start using it automatically" a real, implemented behavior rather
than a manual on-call decision.

## What's Real vs. What's a Contract

Being direct about this distinction matters more here than almost anywhere
else in the codebase, because AI orchestration code is easy to fake in a
way that *looks* complete:

| Component | Status |
|---|---|
| Abstractions, Registry, Router, Cascading, Circuit Breaker, Promotion logic | **Real, fully implemented, unit-tested.** None of this needs a GPU or real weights to be correct — it's pure orchestration logic, exercised in tests via `FakeAIModel`. |
| Dataset quality gate | **Real, fully implemented, unit-tested.** Operates on `DatasetSample` metadata (resolution, contrast, annotation confidence) — doesn't need real images to validate the gating logic itself. |
| Foundation model adapters (`adapters/*.py`) | **Real integration code**, written against each library's actual documented API (HF `transformers`/`diffusers`, `sam2`, `realesrgan`, `gfpgan`, `simple-lama-inpainting`). **Not executed in this environment** — no GPU, no network to fetch multi-GB weights. Verify against the pinned package versions in `requirements-worker.txt` on first real deployment. |
| `Trainer` protocol | **A contract, not an implementation.** `training_orchestrator.py` correctly sequences quality-gate -> train -> evaluate -> register -> promote, but the actual PyTorch/HF training loop for a specific architecture (the thing that would take hours on a GPU and needs a real dataset) is supplied by whoever implements `Trainer` for that architecture. Wiring a fake number generator in here instead would produce a "self-training" demo that trains on nothing and proves nothing. |
| Retraining scheduler | **The decision logic is real** (`should_run_now` is pure and fully tested). **The daemon that calls it on a timer is not included** — that's Celery beat, a Kubernetes CronJob, or APScheduler, a deployment choice for whoever operates this, not application code. |
| `custom-seg` registry entry | **A placeholder, honestly marked `experimental`** with no real weights — exists so the registry schema and promotion flow have something to target once Phase 7 trains an actual first model. |

## Internal Architecture

```
core/ai_orchestrator/
├── abstractions.py             AIModel, Pipeline, Evaluator ABCs; TaskType, ModelStatus, ModelSource enums; ModelMetadata, InferenceRequest, PredictionResult
├── exceptions.py                AI-specific exception hierarchy
├── registry.py                    ModelRegistry -- version-controlled metadata + live adapter instances
├── router.py                       InferenceRouter, CascadePipeline -- selection + cascading
├── circuit_breaker.py             CircuitBreaker -- failure/low-confidence-triggered fallback
├── promotion.py                    ChampionChallengerComparator, AutoPromotionService -- statistical promotion gate
├── training_orchestrator.py       DatasetQualityGate, Trainer protocol, TrainingOrchestrator
├── scheduler.py                    RetrainingSchedule, should_run_now -- pure retraining-cadence decision
├── config/ai_models.yaml           Registry seed config (env-var-driven weights_uri, per model)
└── adapters/
    ├── base_adapter.py              Shared lazy-load + async-bridging base class
    ├── rmbg_adapter.py               Background removal (BRIA RMBG-2.0)
    ├── sam2_adapter.py                Promptable segmentation (Meta SAM 2)
    ├── grounding_dino_adapter.py    Zero-shot detection (lightweight cascade stage)
    ├── real_esrgan_adapter.py       Upscaling
    ├── gfpgan_adapter.py              Face restoration
    ├── codeformer_adapter.py        Face restoration (fidelity-adjustable)
    ├── lama_adapter.py                Inpainting
    ├── sdxl_adapter.py                 Background generation
    ├── controlnet_adapter.py         Structurally-guided generation
    └── custom_model_adapter.py       Generic loader for proprietary TorchScript checkpoints
```

## Dependencies

- Orchestration core: stdlib only, plus `pyyaml` (registry config loading) —
  deliberately dependency-light so it's usable/testable without any ML
  library installed.
- Adapters: each has its own heavy dependency (see each file's docstring),
  all lazily imported inside `_load()`/`_run_inference()` — importing
  `core.ai_orchestrator` itself never requires torch/diffusers/etc.
  installed unless a specific adapter is actually instantiated.

## Configuration

Every model's weight location is environment-variable-driven — see
`.env.example`'s "AI Orchestrator" section for the full list, and
`config/ai_models.yaml` for how each variable maps to a registered model.
Never hardcode a `weights_uri` anywhere else in the codebase; add a new env
var and registry entry instead, even for a one-off experiment.

Tunables: `AI_PROMOTION_SIGNIFICANCE_LEVEL` (default 0.05), `AI_CIRCUIT_BREAKER_FAILURE_THRESHOLD` (default 3), `AI_LOW_CONFIDENCE_THRESHOLD` (default 0.5).

## Public APIs

Diagnostic endpoints under `/api/v1/ai` (see `src/api/v1/ai/router.py`):

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/ai/models` | List every registered model and its status |
| GET | `/api/v1/ai/route?task_type=...` | Explain how a task would currently be routed, without running inference |
| POST | `/api/v1/ai/promote` | Manually trigger challenger evaluation (admin-only; the scheduled/automatic path is `TrainingOrchestrator`) |

Actual image-processing endpoints (`/api/v1/images/*`) that call `InferenceRouter.route()` as part of a real user-facing feature land in Phase 3.

## Internal Workflow

1. A use case builds an `InferenceRequest` and calls `InferenceRouter.route()`.
2. The router checks for a registered cascade, then a circuit breaker, then falls back to the plain champion lookup.
3. Whichever strategy fires returns a normalized `PredictionResult`.
4. Separately, on a schedule (or manual trigger), `TrainingOrchestrator.run()` quality-gates new data, trains a challenger, evaluates it against the champion via `AutoPromotionService`, and promotes it if it wins.

## Security & Reliability Considerations

- **Licensing**: several foundation models here (RMBG-2.0, CodeFormer) require a commercial license for production commercial use, distinct from being free to download — see each adapter's docstring. Verify and record actual license terms in `config/ai_models.yaml`'s `license` field before serving production traffic; the values currently in that file are placeholders reflecting each model's *typical* public license, not a legal confirmation.
- **NSFW/safety**: `sdxl_adapter.py` and `controlnet_adapter.py` treat a flagged generation as zero-confidence so it's never silently returned — this pushes those requests toward a fallback rather than blocking them outright; Phase 8 (Trust & Safety) should decide whether "fallback" or "hard reject" is the right policy before this serves real users.
- **Direct-champion routing has no circuit breaker by default.** A task with only a champion registered (no explicit `register_circuit_breaker` call) has no automatic fallback if that champion starts failing. This is intentional for genuinely non-critical/experimental tasks, but every task that reaches real users should have a circuit breaker registered — don't rely on the router's default.
- **Registry integrity**: `get_champion()` raises loudly (not silently) if more than one champion is found for a task. Treat that exception as a page-worthy signal that `promote()` was bypassed somewhere, not a bug to catch-and-ignore.

## Performance Considerations

- Cascading exists specifically to avoid paying for a heavy model (SAM 2, SDXL) when a lighter one (Grounding DINO, RMBG-2.0) was already confident — tune each `CascadeStage.min_confidence_to_stop` against real measured confidence distributions once there's production traffic, not by guessing.
- All adapter inference runs via `asyncio.to_thread`, keeping the event loop free for other requests — but this means adapter calls consume a thread from Python's default thread pool; under heavy concurrent AI load, consider a dedicated executor sized to actual GPU throughput rather than the default pool size.

## Common Errors & Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `ModelNotFoundError: no champion registered for task '...'` | `config/ai_models.yaml` wasn't loaded, or the task has no `status: champion` entry | Confirm `ModelRegistry.load_from_yaml()` was called at startup; check the YAML |
| `ModelNotFoundError: registry integrity violation: N champions found` | Two entries share `status: champion` for the same task | Fix the YAML or find where `promote()` was bypassed |
| `PromotionCriteriaNotMetError` on every training run | Challenger genuinely isn't better, or benchmark sample size is too small to reach significance | Check `ComparisonResult.delta` and `p_value` in the logged `promotion_rejected` event; a real improvement with too few samples reads as "not significant" — that's the test working correctly, not a bug |
| Adapter raises `ModuleNotFoundError` for torch/diffusers/etc. | Running in an environment using `requirements.txt` instead of `requirements-worker.txt` | Foundation-model adapters only run in the GPU worker process; the API process never needs these installed |

## Maintenance Guide

- Adding a new foundation model: create `adapters/<name>_adapter.py` extending `LazyLoadedAdapter`, add its entry to `config/ai_models.yaml` as `status: experimental` or `challenger`, add its env var(s) to `.env.example`, run it through `AutoPromotionService` before ever setting it to `champion`.
- Adding a new custom-trained model: implement `Trainer` for its architecture, export as TorchScript so `CustomModelAdapter` can serve it without a new adapter file (see `custom_model_adapter.py`'s docstring for why this constraint exists).
- Changing promotion thresholds: `AI_PROMOTION_SIGNIFICANCE_LEVEL` env var — no code change needed.

## Future Extension Points

- **Persisting the registry to a database** instead of in-memory + YAML, once model count and audit requirements outgrow a config file (the `ModelRegistry` interface wouldn't need to change, only its backing store).
- **Multi-armed-bandit routing** (gradually shifting traffic percentage to a challenger instead of an all-or-nothing promotion) — the current binary promote/reject is simpler and matches Prompt 06's stated bar ("statistically significant before promotion"), but a gradual rollout is a natural Phase 9 evolution if promotion mistakes ever prove costly.
- **Per-task circuit breaker defaults enforced by config validation** (reject a `config/ai_models.yaml` load if a production task has no breaker registered) — noted as a gap in Security & Reliability Considerations above, not yet built.
