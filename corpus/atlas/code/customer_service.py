"""Customer service (excerpt).

A customer is a party that buys Atlas products or services.
A contact is a person at a customer account.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Customer:
    cust_id: int
    cust_nm: str
    cust_type: str
    business_unit_id: int

    def is_active(self, last_order_days: int = 365) -> bool:
        """Sales definition: active when an order exists in the window."""
        return last_order_days <= 365


@dataclass
class Contact:
    contact_id: int
    cust_id: int
    first_name: str
    last_name: str

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


def customer_display_name(customer: Customer) -> str:
    # The legal name lives in cust_nm; the ERP calls the same field customer_name.
    return customer.cust_nm.strip()
