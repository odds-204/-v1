from __future__ import annotations
from typing import Any, Dict, List
from collections import Counter

def build_final_package(
    preprocessing_report: Dict[str, Any],
    df_with_stage,
    clustered_sessions,
    network_payload: Dict[str, Any],
    network_metrics: Dict[str, Any],
    pain_points: List[Dict[str, Any]],
    journeys_with_stage: List[Dict[str, Any]],
) -> Dict[str, Any]:
    stage_distribution = {}
    if hasattr(df_with_stage, "empty") and not df_with_stage.empty:
        dist = df_with_stage["stage"].value_counts(normalize=True).to_dict()
        stage_distribution = {k: float(v) for k, v in dist.items()}

    pain_counter = Counter()
    llm_reason_cache = {}
    for pp in pain_points:
        key = pp["event"].get("node_id") or pp["event"].get("screen_name") or "unknown"
        pain_counter[key] += 1
        llm_reason_cache[key] = pp.get("llm_reason", "")

    aggregated_pains = [
        {"node": node, "frequency": freq, "llm_reason": llm_reason_cache.get(node, "")}
        for node, freq in pain_counter.most_common(20)
    ]

    return {
        "meta": {
            "generated_at": __import__("datetime").datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "total_sessions": int(preprocessing_report.get("output_sessions", 0)),
        },
        "preprocessing_summary": preprocessing_report,
        "segmentation_summary": {"stage_distribution": stage_distribution},
        "cluster_summary": {
            "k": int(clustered_sessions["cluster"].nunique()) if hasattr(clustered_sessions, "empty") and not clustered_sessions.empty else 0,
            "cluster_profiles": clustered_sessions.groupby("cluster").size().reset_index(name="size").to_dict(orient="records")
            if hasattr(clustered_sessions, "empty") and not clustered_sessions.empty else [],
        },
        "network_summary": {
            "node_count": int(network_metrics.get("node_count", 0)),
            "edge_count": int(network_metrics.get("edge_count", 0)),
            "bottleneck_nodes": network_metrics.get("bottleneck_nodes", []),
        },
        "pain_points_aggregated": aggregated_pains,
        "journeys_sample": journeys_with_stage[:20],
        "network_payload": network_payload,
    }
