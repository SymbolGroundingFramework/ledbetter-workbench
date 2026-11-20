"""Booking service (excerpt).

A booking is a customer request that reserves capacity before a shipment
exists. Confirming a booking does not create a shipment; dispatch does.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class BookingStatus(str, Enum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


@dataclass
class Booking:
    booking_id: int
    customer_id: int
    lane_id: int | None
    status: BookingStatus
    requested_pickup_at: datetime | None
    created_at: datetime

    def confirm(self) -> None:
        if self.status is not BookingStatus.DRAFT:
            raise ValueError("only draft bookings can be confirmed")
        self.status = BookingStatus.CONFIRMED

    def cancel(self) -> None:
        if self.status in (BookingStatus.IN_TRANSIT, BookingStatus.DELIVERED):
            raise ValueError("cargo already moving; open an exception instead")


def dispatch_shipment(booking: Booking, departed_at: datetime) -> int:
    """Create a shipment for a confirmed booking.

    A shipment is a commercial movement of goods from origin to final
    destination under one booking. The shipment, not the booking, carries
    the cargo lifecycle.
    """
    if booking.status is not BookingStatus.CONFIRMED:
        raise ValueError("booking must be confirmed before dispatch")
    booking.status = BookingStatus.IN_TRANSIT
    # Persistence omitted from this excerpt.
    return booking.booking_id
