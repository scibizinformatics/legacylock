"""Human-friendly inactivity periods -> seconds. Pure Python, no Django.

Calendar units are fixed lengths so the result is unambiguous: 1 month = 30 days, 1 year = 365 days.
The contract itself can only express multiples of 512 s up to 65,535 * 512 s (~388 days); range
checks against that limit live in the serializer / cashscript_service.encode_time_period.
"""

UNIT_SECONDS = {
    "minutes": 60,
    "hours": 3600,
    "days": 86400,
    "weeks": 7 * 86400,
    "months": 30 * 86400,
    "years": 365 * 86400,
}
UNIT_CHOICES = tuple(UNIT_SECONDS)


def to_seconds(value: int, unit: str) -> int:
    if unit not in UNIT_SECONDS:
        raise ValueError(f"Unit must be one of: {', '.join(UNIT_CHOICES)}.")
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError("Value must be a whole number of at least 1.")
    return value * UNIT_SECONDS[unit]
