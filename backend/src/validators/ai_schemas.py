"""
Pydantic schemas for the AI orchestrator diagnostics API.
"""

from datetime import datetime

from pydantic import BaseModel


class ModelMetadataResponse(BaseModel):
    """Public-facing representation of a registered model's metadata."""

    model_id: str
    version: str
    task_type: str
    source: str
    architecture: str
    benchmarks: dict[str, float]
    license: str
    status: str
    registered_at: datetime


class RoutingExplanationResponse(BaseModel):
    """Response for the routing dry-run endpoint."""

    task_type: str
    routing: dict[str, str]


class PromotionRequest(BaseModel):
    """Request body for manually triggering a champion/challenger comparison."""

    challenger_key: str
    champion_scores: list[float]
    challenger_scores: list[float]


class PromotionResponse(BaseModel):
    """Response describing the outcome of a promotion evaluation."""

    promoted: bool
    champion_mean: float
    challenger_mean: float
    delta: float
    p_value: float
