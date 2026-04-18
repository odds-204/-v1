from __future__ import annotations
from typing import Any, Dict, List, Optional
import math
import pandas as pd

class LLMAnalyzer:
    """
    可插拔 LLM 分析接口。
    默认使用启发式 fallback，保留与本地模型 / 外部 API 对接的扩展点。
    """
    def __init__(self, mode: str = "heuristic", client: Any = None):
        self.mode = mode
        self.client = client

    def analyze_reason(self, pain_point: Dict[str, Any]) -> str:
        if self.mode == "heuristic" or self.client is None:
            return self._heuristic_reason(pain_point)
        # 留给外部真实 LLM 推理服务的扩展点
        return self._heuristic_reason(pain_point)

    def _heuristic_reason(self, pain_point: Dict[str, Any]) -> str:
        event = pain_point["event"]
        if event.get("action_type") == "error" or event.get("error_code"):
            return "该痛点更可能由系统错误、服务超时或接口返回异常引起。"
        if event.get("success_flag") is False:
            return "该痛点更可能由关键操作执行失败、校验未通过或目标动作未成功完成引起。"
        if event.get("stage") == "blocked":
            return "该痛点更可能由用户在关键流程中受阻、等待时间过长或连续重试造成。"
        if pain_point.get("reasons") and "emotion_drop" in pain_point["reasons"]:
            return "该痛点更可能由交互反馈与用户预期不一致，导致情绪显著下滑。"
        return "该痛点可能与流程设计复杂、反馈不足或上下文切换造成的理解负担有关。"

def locate_pain_points(df_with_stage: pd.DataFrame, network_metrics: Dict[str, Any]) -> List[Dict[str, Any]]:
    if df_with_stage.empty:
        return []

    bottlenecks = {item["node"] for item in network_metrics.get("bottleneck_nodes", [])}
    pain_points: List[Dict[str, Any]] = []

    event_duration_stats = df_with_stage.groupby("action_type")["event_duration"].agg(["mean", "std"]).fillna(0)

    for sid, g in df_with_stage.groupby("session_id", sort=False):
        g = g.sort_values("event_index").reset_index(drop=True)
        prev_emotion = g["emotion_score"].shift(1)
        g["emotion_drop_delta"] = prev_emotion - g["emotion_score"]
        for idx, row in g.iterrows():
            reasons = []
            act = row.get("action_type")
            if act == "error" or pd.notna(row.get("error_code")):
                reasons.append("error_signal")
            if row.get("success_flag") is False:
                reasons.append("failure_signal")
            stats = event_duration_stats.loc[act] if act in event_duration_stats.index else None
            if stats is not None and row.get("event_duration") is not None:
                threshold = float(stats["mean"] + 2 * stats["std"])
                if not math.isnan(threshold) and float(row["event_duration"]) > threshold and threshold > 0:
                    reasons.append("long_duration")
            if row.get("stage") == "blocked":
                reasons.append("blocked_stage")
            if row.get("node_id") in bottlenecks:
                reasons.append("bottleneck_node")
            if pd.notna(row.get("emotion_drop_delta")) and float(row["emotion_drop_delta"]) >= 0.5:
                reasons.append("emotion_drop")

            if reasons:
                start = max(0, idx - 2)
                end = min(len(g), idx + 3)
                context = g.iloc[start:end].copy()
                for col in ["session_start", "session_end", "event_start", "event_end"]:
                    if col in context.columns and pd.api.types.is_datetime64_any_dtype(context[col]):
                        context[col] = context[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
                context = context.where(pd.notnull(context), None)
                pain_points.append({
                    "session_id": sid,
                    "event_index": int(row["event_index"]),
                    "reasons": reasons,
                    "event": row.where(pd.notnull(row), None).to_dict(),
                    "context_window": context.to_dict(orient="records"),
                })
    return pain_points

def attach_llm_reasons(pain_points: List[Dict[str, Any]], analyzer: Optional[LLMAnalyzer] = None) -> List[Dict[str, Any]]:
    analyzer = analyzer or LLMAnalyzer()
    results = []
    for pp in pain_points:
        enriched = dict(pp)
        enriched["llm_reason"] = analyzer.analyze_reason(pp)
        results.append(enriched)
    return results
