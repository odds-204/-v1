from __future__ import annotations
from typing import Any, Dict, List, Tuple
import math
import re
import pandas as pd
import numpy as np
import networkx as nx
from sklearn.cluster import KMeans, DBSCAN
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from .config import SegmentationConfig, ClusterConfig
from .utils import patternize_screen_name

INTERACTION_ACTIONS = {"interact", "select", "input", "submit"}

def segment_stages(df_clean: pd.DataFrame, cfg: SegmentationConfig | None = None) -> tuple[pd.DataFrame, List[Dict[str, Any]]]:
    cfg = cfg or SegmentationConfig()
    df = df_clean.copy()
    journeys_with_stage: List[Dict[str, Any]] = []
    stage_values = []

    for _, group in df.groupby("session_id", sort=False):
        group = group.sort_values("event_index").copy()
        stages = []
        current_stage = "exploration"
        recent_views = 0

        for i, row in group.iterrows():
            action = row["action_type"]
            gap = row["time_since_prev"]
            is_last = row["event_index"] == group["event_index"].max()

            if action == "complete":
                current_stage = "completion"
                recent_views = 0
            elif action == "exit" or is_last:
                if action == "exit":
                    current_stage = "exit"
                elif current_stage not in {"completion", "blocked"}:
                    current_stage = current_stage
            elif action == "error" or (pd.notna(gap) and gap > cfg.blocked_gap_seconds and action not in {"complete", "exit"}):
                current_stage = "blocked"
                recent_views = 0
            elif action in INTERACTION_ACTIONS:
                current_stage = "interaction"
                recent_views = 0
            elif action in {"view", "navigate"}:
                recent_views += 1
                if current_stage in {"interaction", "blocked"} and recent_views >= cfg.explore_recovery_views:
                    current_stage = "exploration"

            stages.append(current_stage)

        group["stage"] = stages
        stage_values.append(group)
        journey = {
            "session_id": group["session_id"].iloc[0],
            "user_id": group["user_id"].iloc[0],
            "session_start": group["session_start"].iloc[0].strftime("%Y-%m-%dT%H:%M:%SZ"),
            "session_end": group["session_end"].iloc[0].strftime("%Y-%m-%dT%H:%M:%SZ"),
            "attributes": {
                "channel": group["channel"].iloc[0],
                "device_type": group["device_type"].iloc[0],
                "platform": group["platform"].iloc[0],
            },
            "events": group.where(pd.notnull(group), None).assign(
                session_start=group["session_start"].dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                session_end=group["session_end"].dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                event_start=group["event_start"].dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                event_end=group["event_end"].dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            ).to_dict(orient="records"),
        }
        journeys_with_stage.append(journey)

    df_with_stage = pd.concat(stage_values, ignore_index=True) if stage_values else df
    return df_with_stage, journeys_with_stage

def assign_nodes(df_with_stage: pd.DataFrame, low_frequency_threshold: int = 3):
    df = df_with_stage.copy()
    base = np.where(df["context_name"].notna(),
                    df["action_type"].fillna("unknown") + "|" + df["screen_name"].fillna("unknown") + "|" + df["context_name"].fillna("unknown"),
                    df["action_type"].fillna("unknown") + "|" + df["screen_name"].fillna("unknown"))
    df["node_base"] = base
    df["node_id"] = df["node_base"]

    # split by stage
    cross_stage = df.groupby("node_base")["stage"].nunique()
    multi_stage_nodes = set(cross_stage[cross_stage > 1].index)
    stage_mask = df["node_base"].isin(multi_stage_nodes)
    df.loc[stage_mask, "node_id"] = df.loc[stage_mask, "node_base"] + "@" + df.loc[stage_mask, "stage"].fillna("unknown")

    # split by result where failure ratio high
    fail_ratio = df.groupby("node_id")["is_failure"].mean().fillna(0)
    fail_nodes = set(fail_ratio[fail_ratio > 0.3].index)
    fail_mask = df["node_id"].isin(fail_nodes) & df["success_flag"].notna()
    df.loc[fail_mask, "node_id"] = df.loc[fail_mask, "node_id"] + "#" + df.loc[fail_mask, "success_flag"].map(lambda x: "success" if x else "failure")

    # split by platform if behavior varies
    platform_var = df.groupby("node_id")["platform"].nunique().fillna(0)
    platform_nodes = set(platform_var[platform_var > 1].index)
    plat_mask = df["node_id"].isin(platform_nodes) & df["platform"].notna()
    df.loc[plat_mask, "node_id"] = df.loc[plat_mask, "node_id"] + "#plat_" + df.loc[plat_mask, "platform"].fillna("unknown")

    # merge low freq nodes
    node_counts = df["node_id"].value_counts()
    low_nodes = set(node_counts[node_counts < low_frequency_threshold].index)
    df.loc[df["node_id"].isin(low_nodes), "node_id"] = "other"

    mapping = df[["node_base", "node_id"]].drop_duplicates().sort_values(["node_base", "node_id"])
    return df, mapping.to_dict(orient="records")

def build_session_feature_table(df_with_node: pd.DataFrame) -> pd.DataFrame:
    sessions = []
    all_actions = sorted(df_with_node["action_type"].dropna().unique().tolist())
    all_stages = sorted(df_with_node["stage"].dropna().unique().tolist())
    for sid, g in df_with_node.groupby("session_id", sort=False):
        g = g.sort_values("event_index")
        duration = (g["session_end"].iloc[0] - g["session_start"].iloc[0]).total_seconds()
        row = {
            "session_id": sid,
            "event_count": len(g),
            "total_duration": duration,
            "unique_pages": int(g["screen_name"].nunique(dropna=True)),
            "avg_event_gap": float(g["time_since_prev"].dropna().mean()) if g["time_since_prev"].notna().any() else 0.0,
            "interaction_density": float(g["action_type"].isin({"interact", "select", "input", "submit"}).mean()),
            "has_error": int(g["has_error"].any()),
            "has_failure": int(g["is_failure"].any()),
            "completion_count": int((g["action_type"] == "complete").sum()),
            "blocked_seen": int((g["stage"] == "blocked").any()),
            "final_complete": int(g["action_type"].eq("complete").any()),
        }
        for action in all_actions:
            row[f"action_ratio__{action}"] = float((g["action_type"] == action).mean())
        total_stage_duration = g.groupby("stage")["event_duration"].sum()
        denom = max(float(total_stage_duration.sum()), 1.0)
        for stage in all_stages:
            row[f"stage_share__{stage}"] = float(total_stage_duration.get(stage, 0.0) / denom)
        row["action_sequence_text"] = " ".join(g["action_type"].fillna("unknown").astype(str).tolist())
        sessions.append(row)
    return pd.DataFrame(sessions)

def cluster_sessions(feature_df: pd.DataFrame, cfg: ClusterConfig | None = None):
    cfg = cfg or ClusterConfig()
    if feature_df.empty:
        return feature_df.assign(cluster=-1, dbscan_label=-1), {"k": 0, "cluster_profiles": [], "silhouette": None}
    numeric_cols = [c for c in feature_df.columns if c not in {"session_id", "action_sequence_text"}]
    tfidf = TfidfVectorizer(ngram_range=(1, 2), min_df=1)
    text_mat = tfidf.fit_transform(feature_df["action_sequence_text"].fillna(""))
    text_df = pd.DataFrame(text_mat.toarray(), columns=[f"tfidf__{c}" for c in tfidf.get_feature_names_out()])
    X = pd.concat([feature_df[numeric_cols].reset_index(drop=True), text_df.reset_index(drop=True)], axis=1).fillna(0)

    best_k = min(cfg.default_k, max(2, len(X)))
    best_score = -1
    chosen_model = None
    for k in range(2, min(cfg.max_k, len(X)) + 1):
        model = KMeans(n_clusters=k, random_state=cfg.random_state, n_init=10)
        labels = model.fit_predict(X)
        if len(set(labels)) > 1:
            score = silhouette_score(X, labels)
            if score > best_score:
                best_score = score
                best_k = k
                chosen_model = model
    if chosen_model is None:
        chosen_model = KMeans(n_clusters=best_k, random_state=cfg.random_state, n_init=10).fit(X)
        best_score = None
    feature_df = feature_df.copy()
    feature_df["cluster"] = chosen_model.predict(X)
    dbscan = DBSCAN(eps=1.5, min_samples=3)
    feature_df["dbscan_label"] = dbscan.fit_predict(X)

    profiles = []
    for cluster_id, g in feature_df.groupby("cluster"):
        profiles.append({
            "cluster": int(cluster_id),
            "size": int(len(g)),
            "avg_event_count": float(g["event_count"].mean()),
            "avg_total_duration": float(g["total_duration"].mean()),
            "error_rate": float(g["has_error"].mean()),
            "completion_rate": float(g["final_complete"].mean()),
        })
    return feature_df, {"k": int(best_k), "cluster_profiles": profiles, "silhouette": best_score}

def build_network(df_with_node: pd.DataFrame):
    df = df_with_node.sort_values(["session_id", "event_index"]).copy()
    df["next_node"] = df.groupby("session_id")["node_id"].shift(-1)
    edge_df = df[df["next_node"].notna()].groupby(["node_id", "next_node"]).size().reset_index(name="weight")
    G = nx.DiGraph()
    for _, row in edge_df.iterrows():
        G.add_edge(row["node_id"], row["next_node"], weight=int(row["weight"]))

    pagerank = nx.pagerank(G, weight="weight") if len(G) else {}
    indegree = dict(G.in_degree())
    outdegree = dict(G.out_degree())
    betweenness = nx.betweenness_centrality(G, normalized=True, weight="weight") if len(G) else {}
    avg_shortest_path = None
    try:
        if len(G) and nx.is_strongly_connected(G):
            avg_shortest_path = nx.average_shortest_path_length(G)
    except Exception:
        avg_shortest_path = None

    stage_df = df.sort_values(["session_id", "event_index"]).copy()
    stage_df["next_stage"] = stage_df.groupby("session_id")["stage"].shift(-1)
    stage_edges = stage_df[stage_df["next_stage"].notna()].groupby(["stage", "next_stage"]).size().reset_index(name="weight")

    metrics = {
        "node_count": int(G.number_of_nodes()),
        "edge_count": int(G.number_of_edges()),
        "avg_shortest_path": avg_shortest_path,
        "top_pagerank": sorted(
            [{"node": node, "pagerank": float(score), "indegree": int(indegree.get(node, 0)), "outdegree": int(outdegree.get(node, 0)), "betweenness": float(betweenness.get(node, 0.0))}
             for node, score in pagerank.items()],
            key=lambda x: x["pagerank"],
            reverse=True
        )[:10],
        "bottleneck_nodes": [
            item for item in sorted(
                [{"node": node, "pagerank": float(pagerank.get(node, 0.0)), "betweenness": float(betweenness.get(node, 0.0))}
                 for node in G.nodes],
                key=lambda x: (x["betweenness"], x["pagerank"]),
                reverse=True
            )[:10]
        ],
    }

    network_payload = {
        "nodes": [{"id": node} for node in G.nodes()],
        "edges": [{"source": u, "target": v, "weight": int(data["weight"])} for u, v, data in G.edges(data=True)],
        "stage_edges": stage_edges.to_dict(orient="records"),
    }
    return G, network_payload, metrics
