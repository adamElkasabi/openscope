"""Workspace HTTP request/response contracts."""

from __future__ import annotations

from pydantic import BaseModel


class DemoOut(BaseModel):
    inventory_id: int
    run_id: int
