from __future__ import annotations
import math
import re
from typing import Any, Dict, Iterable, List, Optional
import pandas as pd
from .config import NULL_LIKE

def normalize_null(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, str) and value.strip() in NULL_LIKE:
        return None
    return value

def parse_bool(value: Any) -> Optional[bool]:
    value = normalize_null(value)
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if value == 1:
            return True
        if value == 0:
            return False
    if isinstance(value, str):
        s = value.strip().lower()
        if s in {"true", "1", "yes", "y"}:
            return True
        if s in {"false", "0", "no", "n"}:
            return False
    return None

def slugify(value: Any, default: str = "unknown") -> str:
    value = normalize_null(value)
    if value is None:
        return default
    text = str(value).strip().lower()
    text = re.sub(r"[^a-z0-9_/\-{}]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    return text or default

def patternize_screen_name(value: Any) -> str:
    s = slugify(value)
    s = re.sub(r"/\d+", "/{id}", s)
    s = re.sub(r"[0-9a-f]{8,}", "{id}", s)
    return s

def safe_json_records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    records = df.copy()
    for col in records.columns:
        if pd.api.types.is_datetime64_any_dtype(records[col]):
            records[col] = records[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    records = records.where(pd.notnull(records), None)
    return records.to_dict(orient="records")
