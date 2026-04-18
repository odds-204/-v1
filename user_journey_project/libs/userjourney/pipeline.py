from __future__ import annotations
from typing import Any, Dict
import pandas as pd
from .config import PreprocessingConfig, SegmentationConfig, ClusterConfig
from .preprocessing import preprocess_csv, preprocess_dataframe
from .statistics import segment_stages, assign_nodes, build_session_feature_table, cluster_sessions, build_network
from .ml_llm import locate_pain_points, attach_llm_reasons
from .postprocessing import build_final_package

def run_full_pipeline(input_source, preprocessing_cfg: PreprocessingConfig | None = None,
                      segmentation_cfg: SegmentationConfig | None = None,
                      cluster_cfg: ClusterConfig | None = None) -> Dict[str, Any]:
    if isinstance(input_source, pd.DataFrame):
        df_clean, journeys_clean, preprocessing_report = preprocess_dataframe(input_source, preprocessing_cfg)
    else:
        df_clean, journeys_clean, preprocessing_report = preprocess_csv(str(input_source), preprocessing_cfg)

    df_with_stage, journeys_with_stage = segment_stages(df_clean, segmentation_cfg)
    df_with_node, node_mapping = assign_nodes(df_with_stage, (preprocessing_cfg or PreprocessingConfig()).low_frequency_node_threshold)
    feature_df = build_session_feature_table(df_with_node)
    clustered_sessions, cluster_summary = cluster_sessions(feature_df, cluster_cfg)
    graph, network_payload, network_metrics = build_network(df_with_node)
    pain_points = attach_llm_reasons(locate_pain_points(df_with_node, network_metrics))

    pain_lookup = {(pp["session_id"], pp["event_index"]): pp for pp in pain_points}
    for journey in journeys_with_stage:
        for event in journey["events"]:
            key = (journey["session_id"], event["event_index"])
            if key in pain_lookup:
                event["is_pain_point"] = True
                event["llm_reason"] = pain_lookup[key]["llm_reason"]
            else:
                event["is_pain_point"] = False

    final_package = build_final_package(
        preprocessing_report, df_with_node, clustered_sessions, network_payload, network_metrics,
        pain_points, journeys_with_stage,
    )

    return {
        "df_clean": df_with_node,
        "journeys_clean": journeys_with_stage,
        "preprocessing_report": preprocessing_report,
        "feature_df": clustered_sessions,
        "cluster_summary": cluster_summary,
        "network_payload": network_payload,
        "network_metrics": network_metrics,
        "pain_points": pain_points,
        "node_mapping": node_mapping,
        "final_package": final_package,
    }
