"""Small time helpers so every timestamp is stored and returned as UTC."""
from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def to_iso(value: datetime) -> str:
    """ISO-8601 in UTC with a trailing 'Z'.

    SQLite does not keep time zones, so a naive value read back from the
    database is treated as UTC (that is how it was written).
    """
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
