from __future__ import annotations

import argparse
import json
from datetime import date
from typing import Any

from .config import get_settings
from .db import init_db
from .repository import TaskCreate, TaskRepository
from .service import TaskService


PRIORITY_EMOJI = {
    "P1": "🔥",
    "P2": "⚡",
    "P3": "•",
    "P4": "⏸",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OpenClaw Task Agent CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    add_p = sub.add_parser("add")
    add_p.add_argument("title")
    add_p.add_argument("--description", default="")
    add_p.add_argument("--priority", default="P3", choices=["P1", "P2", "P3", "P4"])
    add_p.add_argument("--due", dest="due_date")
    add_p.add_argument("--tag", action="append", default=[])
    add_p.add_argument("--format", choices=["json", "text", "telegram"], default="json")

    list_p = sub.add_parser("list")
    list_p.add_argument("--status", default="pending", choices=["pending", "done", "snooze", "cancelled", "all"])
    list_p.add_argument("--limit", type=int, default=20)
    list_p.add_argument("--format", choices=["json", "text", "telegram"], default="json")

    today_p = sub.add_parser("today")
    today_p.add_argument("--limit", type=int, default=20)
    today_p.add_argument("--format", choices=["json", "text", "telegram"], default="json")

    overdue_p = sub.add_parser("overdue")
    overdue_p.add_argument("--limit", type=int, default=20)
    overdue_p.add_argument("--format", choices=["json", "text", "telegram"], default="json")

    completed_today_p = sub.add_parser("completed-today")
    completed_today_p.add_argument("--date", dest="target_date", default=date.today().isoformat())
    completed_today_p.add_argument("--limit", type=int, default=50)
    completed_today_p.add_argument("--format", choices=["json", "text", "telegram"], default="json")

    show_p = sub.add_parser("show")
    show_p.add_argument("task_id", type=int)
    show_p.add_argument("--format", choices=["json", "text", "telegram"], default="json")

    done_p = sub.add_parser("done")
    done_p.add_argument("task_id", type=int)
    done_p.add_argument("--format", choices=["json", "text", "telegram"], default="json")

    cancel_p = sub.add_parser("cancel")
    cancel_p.add_argument("task_id", type=int)
    cancel_p.add_argument("--format", choices=["json", "text", "telegram"], default="json")

    snooze_p = sub.add_parser("snooze")
    snooze_p.add_argument("task_id", type=int)
    snooze_p.add_argument("--until", required=True)
    snooze_p.add_argument("--format", choices=["json", "text", "telegram"], default="json")

    dashboard_p = sub.add_parser("dashboard")
    dashboard_p.add_argument("--format", choices=["json", "text", "telegram"], default="json")

    return parser


def _format_due(task: dict[str, Any]) -> str:
    due = task.get("due_date")
    if not due:
        return "chưa đặt hạn"

    today_str = date.today().isoformat()
    if due == today_str:
        return "hôm nay"

    return due


def _format_task_line_text(task: dict[str, Any]) -> str:
    due = _format_due(task)
    status = task.get("status", "")
    task_id = task.get("id")
    priority = task.get("priority", "P3")
    title = task.get("title", "")
    return f"#{task_id} {title} | {priority} | {status} | {due}"


def _format_task_line_telegram(task: dict[str, Any]) -> str:
    priority = task.get("priority", "P3")
    emoji = PRIORITY_EMOJI.get(priority, "•")
    due = _format_due(task)
    task_id = task.get("id")
    title = task.get("title", "")
    return f"• #{task_id} {emoji} {title} — {priority} — {due}"


def _format_single_task_text(task: dict[str, Any]) -> str:
    lines = [
        f"ID: {task.get('id')}",
        f"Title: {task.get('title')}",
        f"Status: {task.get('status')}",
        f"Priority: {task.get('priority')}",
        f"Due: {_format_due(task)}",
    ]
    tags = task.get("tags") or []
    if tags:
        lines.append(f"Tags: {', '.join(tags)}")
    if task.get("description"):
        lines.append(f"Description: {task['description']}")
    if task.get("snooze_until"):
        lines.append(f"Snooze until: {task['snooze_until']}")
    if task.get("completed_at"):
        lines.append(f"Completed at: {task['completed_at']}")
    return "\n".join(lines)


def _format_single_task_telegram(task: dict[str, Any]) -> str:
    lines = [
        "📌 Chi tiết task",
        "",
        _format_task_line_telegram(task),
        f"Trạng thái: {task.get('status')}",
    ]
    tags = task.get("tags") or []
    if tags:
        lines.append(f"Tag: {', '.join(tags)}")
    if task.get("snooze_until"):
        lines.append(f"Snooze tới: {task['snooze_until']}")
    if task.get("completed_at"):
        lines.append(f"Hoàn thành lúc: {task['completed_at']}")
    if task.get("description"):
        lines.extend(["", f"Mô tả: {task['description']}"])
    return "\n".join(lines)


def _print_task(task: dict[str, Any], output_format: str) -> None:
    if output_format == "json":
        print(json.dumps(task, ensure_ascii=False, indent=2))
        return
    if output_format == "telegram":
        print(_format_single_task_telegram(task))
        return
    print(_format_single_task_text(task))


def _print_task_list(tasks: list[dict[str, Any]], output_format: str, title: str = "📋 Danh sách task") -> None:
    if output_format == "json":
        print(json.dumps(tasks, ensure_ascii=False, indent=2))
        return

    if not tasks:
        if output_format == "telegram":
            print(f"{title}\n\nKhông có task.")
        else:
            print("No tasks.")
        return

    if output_format == "telegram":
        lines = [title, ""]
        lines.extend(_format_task_line_telegram(task) for task in tasks)
        lines.extend(["", f"Tổng: {len(tasks)} task"])
        print("\n".join(lines))
        return

    for task in tasks:
        print(_format_task_line_text(task))


def _print_dashboard(dashboard: dict[str, Any], output_format: str) -> None:
    if output_format == "json":
        print(json.dumps(dashboard, ensure_ascii=False, indent=2))
        return

    counts = dashboard.get("counts", {})
    due_today = dashboard.get("due_today", 0)
    overdue = dashboard.get("overdue", 0)

    if output_format == "telegram":
        lines = [
            "📊 Tổng quan task",
            "",
            f"Due hôm nay: {due_today}",
            f"Quá hạn: {overdue}",
            f"Counts: {counts}",
        ]
        print("\n".join(lines))
        return

    print(f"Due today: {due_today}")
    print(f"Overdue: {overdue}")
    print(f"Counts: {counts}")


def _filter_overdue(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    today_str = date.today().isoformat()
    out: list[dict[str, Any]] = []
    for task in tasks:
        due = task.get("due_date")
        status = task.get("status")
        if status == "pending" and due and due < today_str:
            out.append(task)
    return out


def _filter_completed_on(tasks: list[dict[str, Any]], target_date: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for task in tasks:
        completed_at = task.get("completed_at") or ""
        if completed_at.startswith(target_date):
            out.append(task)
    return out


def main() -> None:
    settings = get_settings()
    init_db(settings.db_path)
    repo = TaskRepository(settings.db_path)
    service = TaskService(repo)
    args = build_parser().parse_args()

    if args.command == "add":
        task = repo.create_task(
            TaskCreate(
                title=args.title,
                description=args.description,
                priority=args.priority,
                due_date=args.due_date,
                tags=args.tag,
                source="openclaw",
                created_by="openclaw_cli",
            )
        )
        _print_task(task, args.format)
        return

    if args.command == "list":
        tasks = repo.list_tasks(status=args.status, limit=args.limit)
        title = f"📋 Task status={args.status}"
        _print_task_list(tasks, args.format, title=title)
        return

    if args.command == "today":
        tasks = service.list_today(limit=args.limit)
        _print_task_list(tasks, args.format, title="📋 Task hôm nay")
        return

    if args.command == "overdue":
        tasks = repo.list_tasks(status="pending", limit=args.limit)
        overdue_tasks = _filter_overdue(tasks)
        _print_task_list(overdue_tasks, args.format, title="⚠️ Task quá hạn")
        return

    if args.command == "completed-today":
        tasks = repo.list_tasks(status="done", limit=args.limit)
        filtered = _filter_completed_on(tasks, args.target_date)
        title = f"✅ Task hoàn thành ngày {args.target_date}"
        _print_task_list(filtered, args.format, title=title)
        return

    if args.command == "show":
        task = service.show(args.task_id)
        _print_task(task, args.format)
        return

    if args.command == "done":
        task = service.done(args.task_id, actor="openclaw_cli")
        _print_task(task, args.format)
        return

    if args.command == "cancel":
        task = service.cancel(args.task_id, actor="openclaw_cli")
        _print_task(task, args.format)
        return

    if args.command == "snooze":
        task = service.snooze(args.task_id, args.until, actor="openclaw_cli")
        _print_task(task, args.format)
        return

    if args.command == "dashboard":
        dashboard = service.dashboard()
        _print_dashboard(dashboard, args.format)
        return

    raise SystemExit(1)


if __name__ == "__main__":
    main()