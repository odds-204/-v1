from __future__ import annotations
from typing import Any, Dict, List, Tuple
import pandas as pd
import numpy as np
from .config import PreprocessingConfig
from .utils import normalize_null, parse_bool, slugify, safe_json_records

REQUIRED_COLUMNS = [
    "user_id", "session_id", "session_start", "session_end",
    "event_index", "event_start", "event_end", "action_type",
]

OPTIONAL_COLUMNS = [
    "channel", "device_type", "platform", "event_id", "screen_name",
    "context_name", "target_name", "target_type", "success_flag",
    "error_code", "message_content", "emotion_score",
]

def _parse_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in REQUIRED_COLUMNS + OPTIONAL_COLUMNS:
        if col not in df.columns:
            df[col] = None
    df = df[[*(REQUIRED_COLUMNS + [c for c in OPTIONAL_COLUMNS if c not in REQUIRED_COLUMNS])]]
    df = df.applymap(normalize_null)
    for col in ["session_start", "session_end", "event_start", "event_end"]:
        df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
    df["event_index"] = pd.to_numeric(df["event_index"], errors="coerce").astype("Int64")
    df["emotion_score"] = pd.to_numeric(df["emotion_score"], errors="coerce")
    df["success_flag"] = df["success_flag"].map(parse_bool)
    return df

def _check_required(df: pd.DataFrame, report: Dict[str, Any]) -> pd.DataFrame:
    missing_mask = df[["user_id", "session_id", "session_start", "session_end", "event_index", "event_start", "action_type"]].isna().any(axis=1)
    dropped = int(missing_mask.sum())
    report["dropped_rows"] += dropped
    return df.loc[~missing_mask].copy()

def _normalize_fields(df: pd.DataFrame, cfg: PreprocessingConfig, report: Dict[str, Any]) -> pd.DataFrame:
    for col in ["channel", "device_type", "platform", "action_type", "screen_name", "context_name", "target_type"]:
        df[col] = df[col].map(lambda x: slugify(x) if x is not None else None)
    df["target_name"] = df["target_name"].map(lambda x: str(x).strip() if x is not None else None)
    df["message_content"] = df["message_content"].map(lambda x: str(x).strip() if x is not None else None)
    df["error_code"] = df["error_code"].map(lambda x: slugify(x) if x is not None else None)
    unknown_actions = ~df["action_type"].isin(cfg.allowed_action_types)
    report["unknown_action_rows"] = int(unknown_actions.sum())
    df.loc[unknown_actions, "raw_action_type"] = df.loc[unknown_actions, "action_type"]
    df.loc[unknown_actions, "action_type"] = "other"
    invalid_emotion = df["emotion_score"].notna() & ~df["emotion_score"].between(-1, 1)
    report["invalid_emotion_rows"] = int(invalid_emotion.sum())
    df.loc[invalid_emotion, "emotion_score"] = df.loc[invalid_emotion, "emotion_score"].clip(-1, 1)
    return df

def _repair_session(group: pd.DataFrame, cfg: PreprocessingConfig, report: Dict[str, Any]) -> Tuple[pd.DataFrame, List[str], bool]:
    issues: List[str] = []
    group = group.sort_values(["event_start", "event_end", "event_index"], kind="mergesort").copy()
    original_index = group["event_index"].copy()
    group["event_index"] = range(1, len(group) + 1)
    if not original_index.reset_index(drop=True).equals(group["event_index"].astype("Int64").reset_index(drop=True)):
        report["fixed_event_index_sessions"] += 1

    session_start = group["session_start"].iloc[0]
    session_end = group["session_end"].iloc[0]
    severe_violation = False

    if pd.isna(session_start) or pd.isna(session_end) or session_end < session_start:
        issues.append(f"session {group['session_id'].iloc[0]} 会话时间非法")
        severe_violation = True
        return group, issues, severe_violation

    event_end_filled = 0
    if cfg.fill_missing_event_end:
        event_starts = list(group["event_start"])
        event_ends = list(group["event_end"])
        for i in range(len(group)):
            if pd.isna(event_ends[i]):
                event_ends[i] = event_starts[i + 1] if i < len(group) - 1 else session_end
                event_end_filled += 1
        group["event_end"] = event_ends
    report["filled_event_end_count"] += event_end_filled

    if cfg.fill_missing_screen_name:
        last_screen = None
        screens = []
        actions = list(group["action_type"])
        for screen, action in zip(group["screen_name"], actions):
            if screen is not None:
                last_screen = screen
                screens.append(screen)
            elif last_screen is not None and action == "view":
                screens.append(last_screen)
                report["filled_screen_name_count"] += 1
            else:
                screens.append(screen)
        group["screen_name"] = screens

    starts = list(group["event_start"])
    ends = list(group["event_end"])
    for i in range(len(group)):
        if pd.isna(starts[i]) or pd.isna(ends[i]):
            issues.append(f"session {group['session_id'].iloc[0]} 存在不可修复的空时间")
            severe_violation = True
            break

        if starts[i] < session_start:
            delta = (session_start - starts[i]).total_seconds()
            if delta <= cfg.severe_time_violation_seconds:
                starts[i] = session_start
                issues.append(f"event {i+1} event_start 轻微早于 session_start，已截断")
            else:
                severe_violation = True
                issues.append(f"event {i+1} event_start 严重早于 session_start")
        if ends[i] > session_end:
            delta = (ends[i] - session_end).total_seconds()
            if delta <= cfg.severe_time_violation_seconds:
                ends[i] = session_end
                issues.append(f"event {i+1} event_end 轻微晚于 session_end，已截断")
            else:
                severe_violation = True
                issues.append(f"event {i+1} event_end 严重晚于 session_end")
        if ends[i] < starts[i]:
            severe_violation = True
            issues.append(f"event {i+1} event_end 早于 event_start")
        if i > 0 and starts[i] < ends[i - 1]:
            # 非强制互斥，轻微重叠时微调
            overlap = (ends[i - 1] - starts[i]).total_seconds()
            if overlap <= cfg.severe_time_violation_seconds:
                starts[i] = ends[i - 1]
                if ends[i] < starts[i]:
                    ends[i] = starts[i]
                issues.append(f"event {i+1} 与前事件轻微重叠，已微调")
            else:
                issues.append(f"event {i+1} 与前事件存在显著时间重叠")
    group["event_start"] = starts
    group["event_end"] = ends
    return group, issues, severe_violation

def _build_derived(group: pd.DataFrame) -> pd.DataFrame:
    group = group.copy()
    group["event_duration"] = (group["event_end"] - group["event_start"]).dt.total_seconds()
    group["time_since_prev"] = (group["event_start"] - group["event_start"].shift(1)).dt.total_seconds()
    group["prev_action"] = group["action_type"].shift(1)
    group["prev_screen"] = group["screen_name"].shift(1)
    group["prev_context"] = group["context_name"].shift(1)
    group["has_error"] = group["action_type"].eq("error") | group["error_code"].notna()
    group["is_failure"] = group["success_flag"].eq(False)
    return group

def _session_to_journey(group: pd.DataFrame) -> Dict[str, Any]:
    first = group.iloc[0]
    event_cols = [c for c in group.columns if c not in {"channel", "device_type", "platform", "user_id", "session_id", "session_start", "session_end"}]
    events_df = group[event_cols].copy()
    events = safe_json_records(events_df)
    return {
        "session_id": first["session_id"],
        "user_id": first["user_id"],
        "session_start": first["session_start"].strftime("%Y-%m-%dT%H:%M:%SZ"),
        "session_end": first["session_end"].strftime("%Y-%m-%dT%H:%M:%SZ"),
        "attributes": {
            "channel": first.get("channel"),
            "device_type": first.get("device_type"),
            "platform": first.get("platform"),
        },
        "events": events,
    }

def preprocess_dataframe(df: pd.DataFrame, cfg: PreprocessingConfig | None = None):
    cfg = cfg or PreprocessingConfig()
    report: Dict[str, Any] = {
        "input_rows": int(len(df)),
        "input_sessions": int(df["session_id"].nunique()) if "session_id" in df.columns else 0,
        "dropped_rows": 0,
        "fixed_event_index_sessions": 0,
        "filled_event_end_count": 0,
        "filled_screen_name_count": 0,
        "rejected_sessions": 0,
        "unknown_action_rows": 0,
        "invalid_emotion_rows": 0,
        "quality_issues": [],
    }
    df = _parse_dataframe(df)
    df = _check_required(df, report)
    df = _normalize_fields(df, cfg, report)

    repaired_groups = []
    rejected_sessions = []
    for _, group in df.groupby("session_id", sort=False):
        fixed_group, issues, severe = _repair_session(group, cfg, report)
        session_id = group["session_id"].iloc[0]
        if issues:
            report["quality_issues"].extend([f"{session_id}: {msg}" for msg in issues])
        if severe and cfg.drop_invalid_sessions:
            report["rejected_sessions"] += 1
            rejected_sessions.append(session_id)
            continue
        fixed_group = _build_derived(fixed_group)
        session_duration = (fixed_group["session_end"].iloc[0] - fixed_group["session_start"].iloc[0]).total_seconds()
        only_view = set(fixed_group["action_type"].dropna().unique()).issubset({"view", "navigate"})
        if cfg.reject_single_event_sessions and len(fixed_group) <= 1:
            report["rejected_sessions"] += 1
            rejected_sessions.append(session_id)
            continue
        if cfg.reject_too_short_sessions and session_duration < cfg.min_session_seconds:
            report["rejected_sessions"] += 1
            rejected_sessions.append(session_id)
            continue
        if cfg.reject_pure_browse_sessions and only_view:
            report["rejected_sessions"] += 1
            rejected_sessions.append(session_id)
            continue
        repaired_groups.append(fixed_group)

    if repaired_groups:
        df_clean = pd.concat(repaired_groups, ignore_index=True)
    else:
        df_clean = pd.DataFrame(columns=df.columns.tolist() + ["event_duration", "time_since_prev", "prev_action", "prev_screen", "prev_context", "has_error", "is_failure"])

    journeys_clean = [_session_to_journey(g) for _, g in df_clean.groupby("session_id", sort=False)]

    report["output_sessions"] = int(df_clean["session_id"].nunique()) if not df_clean.empty else 0
    report["avg_events_per_session"] = float(len(df_clean) / max(report["output_sessions"], 1))
    dist = df_clean["action_type"].value_counts(normalize=True).to_dict() if not df_clean.empty else {}
    report["action_distribution"] = {k: float(v) for k, v in dist.items()}
    report["rejected_session_ids"] = rejected_sessions

    return df_clean, journeys_clean, report

def preprocess_csv(path: str, cfg: PreprocessingConfig | None = None):
    df = pd.read_csv(path, encoding="utf-8")
    return preprocess_dataframe(df, cfg)
