from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Set

RECOMMENDED_ACTIONS: Set[str] = {
    "view", "navigate", "interact", "select", "input",
    "submit", "wait", "error", "complete", "exit",
}

NULL_LIKE = {"", "null", "none", "nan", "na", "n/a", "NULL", "None", "NaN"}

@dataclass
class PreprocessingConfig:
    timezone: str = "UTC"
    allowed_action_types: Set[str] = field(default_factory=lambda: set(RECOMMENDED_ACTIONS))
    fill_missing_event_end: bool = True
    fill_missing_screen_name: bool = True
    drop_invalid_sessions: bool = True
    reject_pure_browse_sessions: bool = True
    reject_single_event_sessions: bool = True
    reject_too_short_sessions: bool = True
    min_session_seconds: float = 1.0
    blocked_gap_seconds: float = 10.0
    severe_time_violation_seconds: float = 2.0
    low_frequency_node_threshold: int = 3

@dataclass
class SegmentationConfig:
    blocked_gap_seconds: float = 10.0
    explore_recovery_views: int = 3

@dataclass
class ClusterConfig:
    random_state: int = 42
    default_k: int = 4
    max_k: int = 6
