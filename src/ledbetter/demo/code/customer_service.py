"""Customer service (demo excerpt).

A customer is a party that buys a product or service.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Customer:
    customer_id: int
    customer_name: str
    status: str

    @property
    def is_active(self) -> bool:
        """Sales definition: active when the status says so."""
        return self.status == "active"
