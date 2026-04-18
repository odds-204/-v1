from __future__ import annotations
from pathlib import Path
import random
from datetime import datetime, timedelta, timezone
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "synthetic"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CHANNELS = ["organic", "social", "direct"]
DEVICES = ["mobile", "tablet", "desktop"]
PLATFORMS = ["web", "app"]

def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def build_session_rows(scene: str, sid: int, length: int):
    user_id = f"U{sid:05d}"
    session_id = f"{scene[:2].upper()}{sid:05d}"
    session_start = datetime(2026, 4, 17, 8, 0, 0, tzinfo=timezone.utc) + timedelta(minutes=random.randint(0, 2000))
    rows = []
    current = session_start
    if scene == "ecommerce":
        screens = [
            ("home", "home_browsing", "view"),
            ("search", "search_input", random.choice(["navigate", "input"])),
            (f"/product/{random.randint(100,999)}", "product_browsing", "view"),
            ("cart", "cart_review", random.choice(["interact", "select"])),
            ("checkout", "payment_confirmation", "input"),
            ("checkout", "payment_confirmation", "submit"),
        ]
    elif scene == "saas":
        screens = [
            ("login", "authentication", "input"),
            ("workspace", "workspace_browsing", "view"),
            ("workspace", "file_editing", random.choice(["interact", "input"])),
            ("settings", "configuration", random.choice(["navigate", "select"])),
            ("workspace", "save_operation", "submit"),
        ]
    else:
        screens = [
            ("home", "course_discovery", "view"),
            ("course", "lesson_browsing", "navigate"),
            ("lesson", "video_learning", "view"),
            ("quiz", "answer_input", "input"),
            ("quiz", "answer_submission", "submit"),
        ]
    steps = screens[:]
    if random.random() < 0.25:
        steps.insert(-1, (steps[-1][0], steps[-1][1], "wait"))
    if random.random() < 0.3:
        steps.insert(-1, (steps[-1][0], steps[-1][1], "error"))
    steps.append((steps[-1][0], steps[-1][1], random.choice(["complete", "exit"])))

    steps = steps[:max(5, min(length, len(steps) + random.randint(0, 3)))]
    while len(steps) < length:
        steps.insert(-1, random.choice(steps[:-1]))

    channel = random.choice(CHANNELS)
    device = random.choice(DEVICES)
    platform = random.choice(PLATFORMS)

    for idx, (screen, context, action) in enumerate(steps, start=1):
        dur = random.randint(2, 25)
        event_start = current
        current = current + timedelta(seconds=dur)
        event_end = current
        error_code = None
        message = None
        success_flag = None
        emotion = round(random.uniform(0.2, 0.6), 2)
        target_name = None
        target_type = None

        if action in {"input", "submit", "interact", "select"}:
            target_name = random.choice(["search_box", "pay_button", "save_button", "quiz_option", "tab_switcher"])
            target_type = random.choice(["button", "field", "link", "selector"])
            success_flag = True
        if action == "wait":
            target_name = "loading_indicator"
            target_type = "system"
        if action == "error":
            error_code = random.choice(["timeout", "network_error", "card_declined", "validation_error"])
            message = random.choice(["支付失败，请重试", "请求超时", "保存失败", "提交失败"])
            success_flag = False
            emotion = round(random.uniform(-0.8, -0.3), 2)
        if action == "complete":
            success_flag = True
            message = random.choice(["支付成功", "保存成功", "课程完成", "提交成功"])
            emotion = round(random.uniform(0.4, 0.8), 2)
        if action == "exit":
            message = "session_end"

        rows.append({
            "user_id": user_id,
            "session_id": session_id,
            "session_start": None,  # fill later
            "session_end": None,    # fill later
            "channel": channel,
            "device_type": device,
            "platform": platform,
            "event_index": idx,
            "event_id": f"E{scene[:2].upper()}{sid:05d}{idx:02d}",
            "event_start": iso(event_start),
            "event_end": iso(event_end),
            "screen_name": screen,
            "context_name": context,
            "action_type": action,
            "target_name": target_name,
            "target_type": target_type,
            "success_flag": success_flag,
            "error_code": error_code,
            "message_content": message,
            "emotion_score": emotion,
        })

    session_end = current + timedelta(seconds=random.randint(1, 10))
    for row in rows:
        row["session_start"] = iso(session_start)
        row["session_end"] = iso(session_end)
    return rows

def build_dataset(scene: str, sessions: int = 150):
    all_rows = []
    for sid in range(1, sessions + 1):
        length = random.randint(5, 12)
        all_rows.extend(build_session_rows(scene, sid, length))
    return pd.DataFrame(all_rows)

if __name__ == "__main__":
    random.seed(42)
    for scene in ["ecommerce", "saas", "education"]:
        df = build_dataset(scene, sessions=150)
        df.to_csv(OUT_DIR / f"{scene}_journeys.csv", index=False)
        print("generated", scene, len(df))
