"""Envelope and shared response shapes."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PageMeta(BaseModel):
    total: int = Field(..., description="Total matching rows")
    limit: int
    offset: int
    has_more: bool


class Paginated(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int
    has_more: bool


class Message(BaseModel):
    message: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    detail: dict = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class CountByKey(BaseModel):
    key: str
    count: int


class RateByKey(BaseModel):
    key: str
    inspected: int
    defects: int
    defect_rate: float
