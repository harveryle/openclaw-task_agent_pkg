from __future__ import annotations
from .nlp import parse_vietnamese_task
from .repository import TaskCreate, TaskRepository

class TaskService:
    def __init__(self, repo: TaskRepository) -> None:
        self.repo = repo

    def add_task_from_text(self, raw_text: str, actor: str = "telegram") -> dict:
        parsed = parse_vietnamese_task(raw_text)
        return self.repo.create_task(
            TaskCreate(
                title=parsed.title,
                due_date=parsed.due_date,
                priority=parsed.priority,
                tags=parsed.tags,
                source="telegram",
                created_by=actor,
            )
        )

    def list_pending(self, limit: int = 20) -> list[dict]:
        return self.repo.list_tasks(status="pending", due_today_only=False, limit=limit)

    def list_today(self, limit: int = 20) -> list[dict]:
        return self.repo.list_tasks(status="pending", due_today_only=True, limit=limit)

    def done(self, task_id: int, actor: str = "telegram") -> dict:
        return self.repo.update_status(task_id, "done", actor)

    def cancel(self, task_id: int, actor: str = "telegram") -> dict:
        return self.repo.update_status(task_id, "cancelled", actor)

    def snooze(self, task_id: int, until: str, actor: str = "telegram") -> dict:
        return self.repo.snooze(task_id, until, actor)

    def show(self, task_id: int) -> dict:
        return self.repo.get_task(task_id)

    def dashboard(self) -> dict:
        return self.repo.dashboard()

def format_task_line(task: dict) -> str:
    due = f" | due:{task['due_date']}" if task.get("due_date") else ""
    snooze = f" | snooze:{task['snooze_until']}" if task.get("snooze_until") else ""
    tags = f" | tags:{','.join(task.get('tags', []))}" if task.get("tags") else ""
    return f"#{task['id']} [{task['priority']}] {task['title']} ({task['status']}){due}{snooze}{tags}"
