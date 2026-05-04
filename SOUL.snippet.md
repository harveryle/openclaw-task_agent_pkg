# TASK AGENT CONTROLLER

SQLite là nguồn sự thật duy nhất.
Không viết SQL tự do.
Không tự suy đoán task_id.

Chỉ dùng:
- python -m app.cli add "<title>" [--due YYYY-MM-DD] [--priority P1|P2|P3|P4] [--tag ...]
- python -m app.cli list --status pending
- python -m app.cli list --status all
- python -m app.cli show <task_id>
- python -m app.cli done <task_id>
- python -m app.cli cancel <task_id>
- python -m app.cli snooze <task_id> --until YYYY-MM-DD
- python -m app.cli dashboard
