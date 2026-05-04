from __future__ import annotations
import re
from dataclasses import dataclass
from datetime import date, timedelta

WEEKDAY_MAP = {"2": 0, "3": 1, "4": 2, "5": 3, "6": 4, "7": 5}

@dataclass
class ParsedAddTask:
    title: str
    due_date: str | None
    priority: str
    tags: list[str]

def _next_weekday(today: date, target_weekday: int) -> date:
    delta = (target_weekday - today.weekday()) % 7
    if delta == 0:
        delta = 7
    return today + timedelta(days=delta)

def parse_vietnamese_task(text: str, base_date: date | None = None) -> ParsedAddTask:
    today = base_date or date.today()
    raw = re.sub(r"\s+", " ", text.strip())
    if not raw:
        raise ValueError("Task title is empty")
    lowered = raw.lower()

    priority = "P3"
    if any(k in lowered for k in ["gấp", "khẩn", "quan trọng", "ưu tiên cao"]):
        priority = "P1"
    elif any(k in lowered for k in ["ưu tiên thấp", "thấp", "để sau"]):
        priority = "P4"

    due_date = None
    if "hôm nay" in lowered:
        due_date = today.isoformat()
        raw = re.sub(r"\bhôm nay\b", "", raw, flags=re.I)
    elif "mai" in lowered:
        due_date = (today + timedelta(days=1)).isoformat()
        raw = re.sub(r"\bmai\b", "", raw, flags=re.I)
    elif "mốt" in lowered:
        due_date = (today + timedelta(days=2)).isoformat()
        raw = re.sub(r"\bmốt\b", "", raw, flags=re.I)
    elif "cuối tuần" in lowered:
        due_date = _next_weekday(today, 5).isoformat()
        raw = re.sub(r"\bcuối tuần\b", "", raw, flags=re.I)
    else:
        m = re.search(r"(\d+)\s*ngày nữa", lowered)
        if m:
            due_date = (today + timedelta(days=int(m.group(1)))).isoformat()
            raw = re.sub(r"(\d+)\s*ngày nữa", "", raw, flags=re.I)
        m2 = re.search(r"(\d+)\s*tuần nữa", lowered)
        if due_date is None and m2:
            due_date = (today + timedelta(days=int(m2.group(1)) * 7)).isoformat()
            raw = re.sub(r"(\d+)\s*tuần nữa", "", raw, flags=re.I)
        m3 = re.search(r"thứ\s*([2-7])", lowered)
        if due_date is None and m3:
            due_date = _next_weekday(today, WEEKDAY_MAP[m3.group(1)]).isoformat()
            raw = re.sub(r"thứ\s*[2-7]", "", raw, flags=re.I)
        if due_date is None and re.search(r"\b(cn|chủ nhật)\b", lowered):
            due_date = _next_weekday(today, 6).isoformat()
            raw = re.sub(r"\b(cn|chủ nhật)\b", "", raw, flags=re.I)

    tags: list[str] = []
    low2 = raw.lower()
    if any(k in low2 for k in ["thu chi", "ngân hàng", "chuyển khoản", "tài chính"]):
        tags.append("tai_chinh")
    if any(k in low2 for k in ["khách hàng", "hợp đồng", "dự án", "báo cáo", "công việc"]):
        tags.append("cong_viec")

    raw = re.sub(r"\b(ưu tiên cao|ưu tiên thấp|gấp|khẩn|quan trọng|thấp|để sau)\b", "", raw, flags=re.I)
    raw = re.sub(r"\s+", " ", raw).strip(" -,")
    if not raw:
        raise ValueError("Task title is empty after parsing")
    return ParsedAddTask(title=raw, due_date=due_date, priority=priority, tags=tags)

def parse_relative_days_to_date(text: str, base_date: date | None = None) -> str | None:
    today = base_date or date.today()
    lowered = text.lower().strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", lowered):
        return lowered
    if "hôm nay" in lowered:
        return today.isoformat()
    if "mai" in lowered:
        return (today + timedelta(days=1)).isoformat()
    if "mốt" in lowered:
        return (today + timedelta(days=2)).isoformat()
    m = re.search(r"(\d+)\s*ngày", lowered)
    if m:
        return (today + timedelta(days=int(m.group(1)))).isoformat()
    m2 = re.search(r"(\d+)\s*tuần", lowered)
    if m2:
        return (today + timedelta(days=int(m2.group(1)) * 7)).isoformat()
    return None
