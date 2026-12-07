from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from typing import Any


WEEKDAY_NAMES = "一二三四五六日"
CATEGORY_RULES = {
    "学习": ("作业", "报告", "复习", "考试", "论文", "课程", "实验", "预习", "答辩"),
    "事务": ("提交", "报名", "打印", "盖章", "请假", "缴费", "材料", "会议"),
    "生活": ("吃饭", "食堂", "取快递", "洗衣", "运动", "跑步", "校园跑", "锻炼", "买", "预约"),
}
PRIORITY_WORDS = ("紧急", "截止", "今天", "今晚", "明天", "提交", "考试", "报名", "答辩")


def _parse_clock(text: str) -> tuple[int, int, bool]:
    pattern = r"(上午|早上|中午|下午|晚上)?\s*(\d{1,2})\s*(?:[:：点时])\s*(\d{1,2})?\s*分?"
    match = re.search(pattern, text)
    if not match:
        return 18, 0, False

    period, hour_text, minute_text = match.groups()
    hour = int(hour_text)
    minute = int(minute_text or 0)

    if period in {"下午", "晚上"} and hour < 12:
        hour += 12
    if period == "中午" and hour < 11:
        hour += 12
    if hour == 24:
        hour = 0
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        return 18, 0, False
    return hour, minute, True


def _apply_period_if_missing(text: str, parsed: datetime) -> datetime:
    if re.search(r"(上午|早上|中午|下午|晚上)\s*\d{1,2}\s*(?:[:：点时])", text):
        return parsed
    if "今晚" in text or "明晚" in text:
        return parsed.replace(hour=(parsed.hour % 12) + 12)
    if "下午" in text:
        return parsed.replace(hour=(parsed.hour % 12) + 12)
    return parsed


def _parse_deadline(text: str, now: datetime) -> datetime:
    hour, minute, has_clock = _parse_clock(text)
    base_date = now.date()

    if "后天" in text:
        base_date += timedelta(days=2)
    elif "明天" in text or "明晚" in text:
        base_date += timedelta(days=1)
    elif "今天" in text or "今晚" in text:
        base_date = now.date()
    else:
        weekday_match = re.search(r"(下)?周([一二三四五六日天])(?:前|之前)?", text)
        if weekday_match:
            next_week, weekday_text = weekday_match.groups()
            target_index = 6 if weekday_text == "天" else WEEKDAY_NAMES.index(weekday_text)
            current_index = now.weekday()
            days_ahead = (target_index - current_index) % 7
            if next_week:
                days_ahead += 7
            if days_ahead == 0 and not has_clock:
                days_ahead = 7
            base_date += timedelta(days=days_ahead)
        elif has_clock:
            candidate = datetime.combine(base_date, datetime.min.time()).replace(hour=hour, minute=minute)
            if candidate <= now:
                base_date += timedelta(days=1)

    if not has_clock and not any(token in text for token in ("今天", "今晚", "明天", "明晚", "后天")) and "周" not in text:
        base_date = now.date() + timedelta(days=1)

    deadline = datetime.combine(base_date, datetime.min.time()).replace(
        hour=hour if has_clock else 18,
        minute=minute if has_clock else 0,
    )
    deadline = _apply_period_if_missing(text, deadline)
    if deadline <= now and base_date == now.date():
        deadline += timedelta(days=1)
    return deadline


def _parse_duration(text: str) -> int:
    hour_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:个)?小时", text)
    minute_match = re.search(r"(\d+)\s*分钟", text)
    total = 0
    if hour_match:
        total += round(float(hour_match.group(1)) * 60)
    if minute_match:
        total += int(minute_match.group(1))
    return min(max(total or 60, 15), 480)


def _classify(text: str) -> str:
    scores = {category: sum(word in text for word in words) for category, words in CATEGORY_RULES.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else "其他"


def _clean_title(text: str) -> str:
    title = text.strip()
    remove_patterns = [
        r"(今天|明天|后天|今晚|明晚|下?周[一二三四五六日天](?:前|之前)?)",
        r"(上午|早上|中午|下午|晚上)?\s*\d{1,2}\s*(?:[:：点时])\s*\d{0,2}\s*分?(?:前|之前)?",
        r"预计(?:需要|花费)?\s*\d+(?:\.\d+)?\s*(?:个)?小时",
        r"预计(?:需要|花费)?\s*\d+\s*分钟",
        r"提醒我|帮我安排|安排一下|请帮我|需要完成|要完成",
    ]
    for pattern in remove_patterns:
        title = re.sub(pattern, " ", title)
    title = re.sub(r"[，,。；;]+", " ", title)
    title = re.sub(r"\s+", " ", title).strip(" -：:")
    return title[:42] or "待安排任务"


def _urgency_level(deadline: datetime, text: str, now: datetime) -> tuple[int, str]:
    hours_left = max((deadline - now).total_seconds() / 3600, 0)
    if hours_left <= 12:
        score = 96
    elif hours_left <= 24:
        score = 88
    elif hours_left <= 48:
        score = 78
    elif hours_left <= 72:
        score = 64
    elif hours_left <= 168:
        score = 44
    else:
        score = 22
    score += min(sum(word in text for word in PRIORITY_WORDS) * 4, 16)
    score = min(score, 100)
    if score >= 78:
        return score, "高"
    if score >= 48:
        return score, "中"
    return score, "低"


def _schedule_blocks(deadline: datetime, duration: int, now: datetime) -> list[dict[str, str]]:
    if deadline <= now:
        return []

    start = now.replace(second=0, microsecond=0) + timedelta(minutes=10)
    next_quarter = (start.minute // 15 + 1) * 15
    if next_quarter == 60:
        start = start.replace(minute=0) + timedelta(hours=1)
    else:
        start = start.replace(minute=next_quarter)

    blocks: list[dict[str, str]] = []
    remaining = duration
    cursor = start
    while remaining > 0 and cursor < deadline and len(blocks) < 3:
        minutes = min(45, remaining, max(int((deadline - cursor).total_seconds() // 60), 0))
        if minutes < 10:
            break
        end = cursor + timedelta(minutes=minutes)
        blocks.append(
            {
                "start": cursor.strftime("%H:%M"),
                "end": end.strftime("%H:%M"),
                "label": "专注推进" if not blocks else "继续完善",
            }
        )
        remaining -= minutes
        cursor = end + timedelta(minutes=10)
    return blocks


def parse_task(text: str, now: datetime | None = None) -> dict[str, Any]:
    """Parse a free-form Chinese task into a deterministic, demo-safe plan."""
    now = now or datetime.now()
    text = " ".join(text.strip().split())
    if not text:
        raise ValueError("请输入任务内容")

    deadline = _parse_deadline(text, now)
    duration = _parse_duration(text)
    urgency_score, priority = _urgency_level(deadline, text, now)
    category = _classify(text)
    title = _clean_title(text)
    blocks = _schedule_blocks(deadline, duration, now)
    hours_left = (deadline - now).total_seconds() / 3600
    is_run_task = any(keyword in text for keyword in ("校园跑", "跑步", "晨跑", "夜跑"))

    if is_run_task:
        next_action = "先热身，再沿熟悉路线完成校园跑，结束后慢走拉伸"
        run_labels = ("热身开跑", "慢走与拉伸", "收尾放松")
        for index, block in enumerate(blocks):
            block["label"] = run_labels[min(index, len(run_labels) - 1)]
    elif priority == "高":
        next_action = "先完成最小可交付版本，再补充格式与细节"
    elif category == "学习":
        next_action = "拆出一个可在 45 分钟内完成的小步骤"
    elif category == "事务":
        next_action = "核对所需材料并提前处理外部依赖"
    else:
        next_action = "确定开始时间，并设置提前 10 分钟提醒"

    return {
        "raw_text": text,
        "title": title,
        "deadline": deadline,
        "deadline_text": deadline.strftime("%m月%d日 %H:%M"),
        "duration_minutes": duration,
        "duration_text": f"{duration} 分钟" if duration < 60 else f"{duration / 60:g} 小时",
        "category": category,
        "priority": priority,
        "urgency_score": urgency_score,
        "hours_left": round(hours_left, 1),
        "next_action": next_action,
        "schedule_blocks": blocks,
        "ai_mode": "本地智能解析",
    }


CANTEENS = (
    {
        "id": "east",
        "name": "东区一食堂",
        "short": "东一",
        "feature": "自选快餐 · 面食",
        "walk_minutes": 4,
        "popularity": 1.04,
        "peak_shift": -5,
    },
    {
        "id": "central",
        "name": "中心食堂",
        "short": "中心",
        "feature": "窗口多 · 选择丰富",
        "walk_minutes": 7,
        "popularity": 1.00,
        "peak_shift": 0,
    },
    {
        "id": "west",
        "name": "西区风味餐厅",
        "short": "西区",
        "feature": "风味档口 · 小炒",
        "walk_minutes": 10,
        "popularity": 0.91,
        "peak_shift": 8,
    },
)


def _meal_curve(minute_of_day: int, weekday: int) -> float:
    lunch_peak = 12 * 60 + (20 if weekday >= 5 else 5)
    dinner_peak = 18 * 60 + (20 if weekday >= 5 else 0)
    lunch_width = 37 if weekday < 5 else 45
    dinner_width = 40 if weekday < 5 else 48
    lunch = math.exp(-0.5 * ((minute_of_day - lunch_peak) / lunch_width) ** 2)
    dinner = math.exp(-0.5 * ((minute_of_day - dinner_peak) / dinner_width) ** 2)
    return 16 + 79 * max(lunch, dinner)


def crowd_at(canteen: dict[str, Any], moment: datetime) -> dict[str, Any]:
    minute_of_day = moment.hour * 60 + moment.minute
    base = _meal_curve(minute_of_day, moment.weekday()) * canteen["popularity"]
    wave = 6.5 * math.sin((minute_of_day + canteen["peak_shift"] * 3) / 18)
    pulse = 3.2 * math.cos((minute_of_day + canteen["walk_minutes"]) / 9)
    index = int(max(4, min(99, base + wave + pulse)))
    if index < 35:
        label, color = "空闲", "#17845B"
    elif index < 62:
        label, color = "适中", "#B7791F"
    elif index < 82:
        label, color = "拥挤", "#D1682B"
    else:
        label, color = "高峰", "#B83B3B"
    wait_minutes = max(1, round(((index / 100) ** 2) * 26 - 1))
    return {
        **canteen,
        "index": index,
        "label": label,
        "color": color,
        "wait_minutes": wait_minutes,
    }


def canteen_snapshot(moment: datetime | None = None) -> list[dict[str, Any]]:
    moment = moment or datetime.now()
    return [crowd_at(canteen, moment) for canteen in CANTEENS]


def best_canteen_window(
    canteen: dict[str, Any],
    moment: datetime | None = None,
    horizon_minutes: int = 150,
) -> tuple[dict[str, Any], datetime]:
    moment = moment or datetime.now()
    base = moment.replace(second=0, microsecond=0)
    base += timedelta(minutes=(10 - base.minute % 10) % 10)
    candidates = [
        (crowd_at(canteen, base + timedelta(minutes=offset)), base + timedelta(minutes=offset))
        for offset in range(0, horizon_minutes + 1, 10)
    ]
    return min(candidates, key=lambda pair: pair[0]["index"])


def campus_recommendation(moment: datetime | None = None) -> dict[str, Any]:
    moment = moment or datetime.now()
    snapshot = sorted(canteen_snapshot(moment), key=lambda item: item["index"])
    current = snapshot[0]
    best, best_time = best_canteen_window(current, moment)
    return {
        "current_best": current,
        "recommended_time": best_time.strftime("%H:%M"),
        "recommended_index": best["index"],
        "saved_wait": max(0, current["wait_minutes"] - best["wait_minutes"]),
        "snapshot": snapshot,
    }


def priority_style(priority: str) -> str:
    return {"高": "#B83B3B", "中": "#B7791F", "低": "#17845B"}.get(priority, "#60706D")

