"""
Booking status state machine.

Allowed transitions (→ means "can move to"):
  pending    → confirmed, cancelled
  confirmed  → assigned, cancelled
  assigned   → in_progress, cancelled
  in_progress → completed
  completed  → (terminal)
  cancelled  → (terminal)

Role constraints:
  - customer: pending/confirmed → cancelled only
  - caretaker: assigned → in_progress → completed
  - admin: any valid transition
"""
from rest_framework.exceptions import ValidationError

from .models import BookingStatus

# Full valid transition graph
VALID_TRANSITIONS: dict[str, list[str]] = {
    BookingStatus.PENDING: [BookingStatus.CONFIRMED, BookingStatus.CANCELLED],
    BookingStatus.CONFIRMED: [BookingStatus.ASSIGNED, BookingStatus.CANCELLED],
    BookingStatus.ASSIGNED: [BookingStatus.IN_PROGRESS, BookingStatus.CANCELLED],
    BookingStatus.IN_PROGRESS: [BookingStatus.COMPLETED],
    BookingStatus.COMPLETED: [],
    BookingStatus.CANCELLED: [],
}

# What each role may trigger (subset of VALID_TRANSITIONS)
ROLE_ALLOWED_TRANSITIONS: dict[str, dict[str, list[str]]] = {
    "customer": {
        BookingStatus.PENDING: [BookingStatus.CANCELLED],
        BookingStatus.CONFIRMED: [BookingStatus.CANCELLED],
    },
    "caretaker": {
        BookingStatus.ASSIGNED: [BookingStatus.IN_PROGRESS],
        BookingStatus.IN_PROGRESS: [BookingStatus.COMPLETED],
    },
    "admin": VALID_TRANSITIONS,  # admin can trigger all valid transitions
}


def validate_transition(current_status: str, new_status: str, role: str) -> None:
    """
    Raise ValidationError if the transition is not allowed for the given role.
    """
    if current_status == new_status:
        return  # no-op, allow

    globally_valid = new_status in VALID_TRANSITIONS.get(current_status, [])
    if not globally_valid:
        raise ValidationError(
            f"Invalid status transition: {current_status!r} → {new_status!r}."
        )

    role_transitions = ROLE_ALLOWED_TRANSITIONS.get(role, {})
    role_valid = new_status in role_transitions.get(current_status, [])
    if not role_valid:
        raise ValidationError(
            f"Your role ({role!r}) cannot perform transition "
            f"{current_status!r} → {new_status!r}."
        )
