# utils.py
from datetime import datetime, timezone

def utcnow() -> datetime:
    """Наивный UTC — единое время для БД и сравнений."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

def iso(dt: datetime) -> str:
    """'Z' в конце, чтобы JS new Date() корректно понял UTC (важно для таймера)."""
    return dt.isoformat() + "Z"