from __future__ import annotations
import logging
import re
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from .config import get_settings
from .db import init_db
from .nlp import parse_relative_days_to_date
from .repository import TaskRepository
from .service import TaskService, format_task_line

logging.basicConfig(format="%(asctime)s %(name)s %(levelname)s %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()
init_db(settings.db_path)
service = TaskService(TaskRepository(settings.db_path))

def _is_allowed(update: Update) -> bool:
    chat_id = update.effective_chat.id if update.effective_chat else None
    return chat_id in settings.allowed_chat_ids

async def _guard(update: Update) -> bool:
    if not _is_allowed(update):
        if update.message:
            await update.message.reply_text("Unauthorized chat.")
        return False
    return True

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _guard(update):
        return
    await update.message.reply_text(
        "Task bot ready.\n"
        "Bạn có thể dùng lệnh hoặc nhắn tự nhiên.\n"
        "/new <task>\n/list\n/today\n/show <id>\n/done <id>\n/cancel <id>\n/snooze <id> <YYYY-MM-DD>"
    )

async def new_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _guard(update):
        return
    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text("Ví dụ: /new gọi khách hàng mai gấp")
        return
    try:
        task = service.add_task_from_text(text, actor=f"telegram:{update.effective_user.id}")
        await update.message.reply_text("Đã tạo:\n" + format_task_line(task))
    except Exception as e:
        await update.message.reply_text(f"Lỗi tạo task: {e}")

async def list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _guard(update):
        return
    tasks = service.list_pending(limit=20)
    await update.message.reply_text("\n".join(format_task_line(t) for t in tasks) if tasks else "Không có task pending.")

async def today_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _guard(update):
        return
    tasks = service.list_today(limit=20)
    await update.message.reply_text("\n".join(format_task_line(t) for t in tasks) if tasks else "Không có task tới hạn hôm nay.")

async def show_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _guard(update):
        return
    if not context.args:
        await update.message.reply_text("Dùng: /show <task_id>")
        return
    try:
        task = service.show(int(context.args[0]))
        await update.message.reply_text(format_task_line(task))
    except Exception as e:
        await update.message.reply_text(str(e))

async def done_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _guard(update):
        return
    if not context.args:
        await update.message.reply_text("Dùng: /done <task_id>")
        return
    try:
        task = service.done(int(context.args[0]), actor=f"telegram:{update.effective_user.id}")
        await update.message.reply_text("Đã done:\n" + format_task_line(task))
    except Exception as e:
        await update.message.reply_text(str(e))

async def cancel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _guard(update):
        return
    if not context.args:
        await update.message.reply_text("Dùng: /cancel <task_id>")
        return
    try:
        task = service.cancel(int(context.args[0]), actor=f"telegram:{update.effective_user.id}")
        await update.message.reply_text("Đã huỷ:\n" + format_task_line(task))
    except Exception as e:
        await update.message.reply_text(str(e))

async def snooze_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _guard(update):
        return
    if len(context.args) < 2:
        await update.message.reply_text("Dùng: /snooze <task_id> <YYYY-MM-DD>")
        return
    try:
        task = service.snooze(int(context.args[0]), context.args[1], actor=f"telegram:{update.effective_user.id}")
        await update.message.reply_text("Đã snooze:\n" + format_task_line(task))
    except Exception as e:
        await update.message.reply_text(str(e))

async def natural_text_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _guard(update):
        return
    if not update.message or not update.message.text:
        return
    text = update.message.text.strip()
    lower = text.lower()
    try:
        if lower in {"check task", "task", "việc hôm nay", "hôm nay có gì"}:
            dashboard = service.dashboard()
            tasks = service.list_pending(limit=10)
            lines = [f"Tổng quan: due_today={dashboard['due_today']} | overdue={dashboard['overdue']} | counts={dashboard['counts']}"]
            lines.extend(format_task_line(t) for t in tasks) if tasks else lines.append("Không có task pending.")
            await update.message.reply_text("\n".join(lines))
            return

        m_done = re.search(r"\b(xong|done|hoàn thành)\s+(task\s*)?(\d+)\b", lower)
        if m_done:
            task = service.done(int(m_done.group(3)), actor=f"telegram:{update.effective_user.id}")
            await update.message.reply_text("Đã done:\n" + format_task_line(task))
            return

        m_cancel = re.search(r"\b(huỷ|hủy|bỏ)\s+(task\s*)?(\d+)\b", lower)
        if m_cancel:
            task = service.cancel(int(m_cancel.group(3)), actor=f"telegram:{update.effective_user.id}")
            await update.message.reply_text("Đã huỷ:\n" + format_task_line(task))
            return

        m_show = re.search(r"\b(xem|show)\s+(task\s*)?(\d+)\b", lower)
        if m_show:
            task = service.show(int(m_show.group(3)))
            await update.message.reply_text(format_task_line(task))
            return

        m_snooze = re.search(r"\b(nhắc lại|dời|để sau)\s+(task\s*)?(\d+)\s+(.*)$", lower)
        if m_snooze:
            task_id = int(m_snooze.group(3))
            until = parse_relative_days_to_date(m_snooze.group(4))
            if not until:
                await update.message.reply_text("Không hiểu thời gian snooze. Ví dụ: 'nhắc lại 5 sau 3 ngày'")
                return
            task = service.snooze(task_id, until, actor=f"telegram:{update.effective_user.id}")
            await update.message.reply_text("Đã snooze:\n" + format_task_line(task))
            return

        task = service.add_task_from_text(text, actor=f"telegram:{update.effective_user.id}")
        await update.message.reply_text("Đã tạo:\n" + format_task_line(task))
    except Exception as e:
        await update.message.reply_text(f"Lỗi: {e}")

def main() -> None:
    app = Application.builder().token(settings.telegram_bot_token).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("new", new_cmd))
    app.add_handler(CommandHandler("list", list_cmd))
    app.add_handler(CommandHandler("today", today_cmd))
    app.add_handler(CommandHandler("show", show_cmd))
    app.add_handler(CommandHandler("done", done_cmd))
    app.add_handler(CommandHandler("cancel", cancel_cmd))
    app.add_handler(CommandHandler("snooze", snooze_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, natural_text_router))
    logger.info("Starting Telegram bot")
    app.run_polling()

if __name__ == "__main__":
    main()
