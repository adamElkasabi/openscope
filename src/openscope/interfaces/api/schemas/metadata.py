"""Metadata HTTP request/response contracts."""

from __future__ import annotations

from pydantic import BaseModel


class CategoryOut(BaseModel):
    value: int
    label: str


class Meta(BaseModel):
    version: str
    datasets: list[str]
    gwp_sets: list[str]
    scope3_categories: list[CategoryOut]
    llm_enabled: bool
    demo_available: bool
    public_demo: bool
