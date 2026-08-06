from app.utils.helpers import build_pagination_info, calculate_duration, deep_serialize
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from uuid import UUID
from enum import Enum


class Color(Enum):
    RED = "red"


def test_deep_serialize():
    data = {
        "d": datetime(2024, 1, 1, tzinfo=timezone.utc),
        "n": Decimal("1.5"),
        "u": UUID("00000000-0000-0000-0000-000000000001"),
        "e": Color.RED,
    }
    out = deep_serialize(data)
    assert out["e"] == "red"
    assert out["n"] == 1.5
    assert "2024-01-01" in out["d"]


def test_pagination_and_duration():
    info = build_pagination_info(1, 10, 25)
    assert info["total_pages"] == 3
    assert info["has_next"] is True
    start = datetime.now(timezone.utc)
    end = start + timedelta(seconds=5)
    assert calculate_duration(start, end) == 5.0
