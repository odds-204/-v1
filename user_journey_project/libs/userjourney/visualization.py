from __future__ import annotations
from typing import Any, Dict, List
import plotly.graph_objects as go

STAGE_COLORS = {
    "exploration": "rgba(180,180,180,0.15)",
    "interaction": "rgba(80,180,120,0.15)",
    "blocked": "rgba(220,80,80,0.18)",
    "completion": "rgba(230,190,80,0.18)",
    "exit": "rgba(120,120,120,0.12)",
}

ACTION_SYMBOLS = {
    "view": "circle",
    "navigate": "circle-open",
    "interact": "square",
    "select": "diamond",
    "input": "triangle-up",
    "submit": "triangle-right",
    "wait": "hourglass",
    "error": "x",
    "complete": "star",
    "exit": "line-ns-open",
}

class UserJourneyPlot:
    def __init__(self, journey: Dict[str, Any]):
        self.journey = journey
        self.fig = go.Figure()

    def add_timeline(self):
        events = self.journey["events"]
        x = [e["event_start"] for e in events]
        y = [1 for _ in events]
        texts = [
            f"{e.get('action_type')} | screen={e.get('screen_name')} | target={e.get('target_name')} | stage={e.get('stage')}"
            for e in events
        ]
        symbols = [ACTION_SYMBOLS.get(e.get("action_type"), "circle") for e in events]
        self.fig.add_trace(go.Scatter(
            x=x, y=y, mode="lines+markers", text=texts,
            hovertemplate="%{text}<extra></extra>",
            marker=dict(size=12, symbol=symbols),
            line=dict(width=2),
            name="timeline",
        ))
        self.fig.update_yaxes(showticklabels=False, title="")
        return self

    def add_stage_bands(self):
        events = self.journey["events"]
        if not events:
            return self
        start_idx = 0
        current_stage = events[0].get("stage")
        for i in range(1, len(events) + 1):
            if i == len(events) or events[i].get("stage") != current_stage:
                x0 = events[start_idx]["event_start"]
                x1 = events[i - 1]["event_end"]
                self.fig.add_vrect(
                    x0=x0, x1=x1,
                    fillcolor=STAGE_COLORS.get(current_stage, "rgba(0,0,0,0.05)"),
                    opacity=0.35, line_width=0,
                    annotation_text=current_stage, annotation_position="top left",
                )
                if i < len(events):
                    start_idx = i
                    current_stage = events[i].get("stage")
        return self

    def add_pain_point_markers(self):
        pain_events = [e for e in self.journey["events"] if e.get("is_pain_point")]
        if not pain_events:
            return self
        self.fig.add_trace(go.Scatter(
            x=[e["event_start"] for e in pain_events],
            y=[1 for _ in pain_events],
            mode="markers",
            marker=dict(size=16, symbol="x"),
            text=[e.get("llm_reason", "pain point") for e in pain_events],
            hovertemplate="%{text}<extra></extra>",
            name="pain_points",
        ))
        return self

    def add_emotion_trace(self):
        events = [e for e in self.journey["events"] if e.get("emotion_score") is not None]
        if not events:
            return self
        self.fig.add_trace(go.Scatter(
            x=[e["event_start"] for e in events],
            y=[e["emotion_score"] for e in events],
            mode="lines+markers",
            yaxis="y2",
            name="emotion",
        ))
        self.fig.update_layout(
            yaxis2=dict(overlaying="y", side="right", range=[-1.05, 1.05], title="emotion"),
        )
        return self

    def to_json(self):
        self.fig.update_layout(
            title=f"Journey {self.journey.get('session_id')}",
            xaxis_title="time",
            template="plotly_white",
            height=480,
        )
        return self.fig.to_plotly_json()

    def show(self):
        self.fig.show()
