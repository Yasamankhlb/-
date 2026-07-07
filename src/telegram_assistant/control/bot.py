from __future__ import annotations

from collections.abc import Awaitable, Callable

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from telegram_assistant.config import get_settings
from telegram_assistant.db.models import Draft, Message
from telegram_assistant.db.repository import Repository
from telegram_assistant.db.session import get_db
from telegram_assistant.policy.engine import PolicyEngine
from telegram_assistant.services.approval_queue import ApprovalQueue
from telegram_assistant.services.kill_switch import activate_kill_switch, deactivate_kill_switch
from telegram_assistant.utils.logging import setup_logging

logger = setup_logging()


class ControlBot:
    def __init__(
        self,
        policy_engine: PolicyEngine,
        send_approved: Callable[[int], Awaitable[bool]] | None = None,
    ):
        self._settings = get_settings()
        self._policy_engine = policy_engine
        self._send_approved = send_approved
        self._pending_edits: dict[int, int] = {}
        self._app: Application | None = None

    def build_app(self) -> Application:
        app = (
            Application.builder()
            .token(self._settings.control_bot_token)
            .build()
        )
        app.add_handler(CommandHandler("start", self._cmd_start))
        app.add_handler(CommandHandler("status", self._cmd_status))
        app.add_handler(CommandHandler("kill", self._cmd_kill))
        app.add_handler(CommandHandler("resume", self._cmd_resume))
        app.add_handler(CommandHandler("pending", self._cmd_pending))
        app.add_handler(CallbackQueryHandler(self._on_callback))
        app.add_handler(
            MessageHandler(filters.TEXT & filters.REPLY, self._on_edit_reply)
        )
        self._app = app
        return app

    async def send_to_operator(self, text: str) -> None:
        if self._app and self._app.bot:
            await self._app.bot.send_message(
                chat_id=self._settings.operator_telegram_user_id,
                text=text,
            )

    async def notify_approval(
        self, draft: Draft, chat_id: int, preview_text: str, chat_title: str
    ) -> int | None:
        if not self._app or not self._app.bot:
            return None

        keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("✅ تایید", callback_data=f"approve:{draft.id}"),
                    InlineKeyboardButton("❌ رد", callback_data=f"reject:{draft.id}"),
                ],
                [
                    InlineKeyboardButton("✏️ ویرایش", callback_data=f"edit:{draft.id}"),
                ],
            ]
        )
        text = (
            f"📩 پیش‌نویس پاسخ\n"
            f"چت: {chat_title}\n"
            f"پیشنهاد:\n{preview_text}"
        )
        msg = await self._app.bot.send_message(
            chat_id=self._settings.operator_telegram_user_id,
            text=text,
            reply_markup=keyboard,
        )
        return msg.message_id

    async def _cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_operator(update):
            return
        await update.message.reply_text(
            "کنترل دستیار فعال است.\n"
            "دستورات: /status /pending /kill /resume"
        )

    async def _cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_operator(update):
            return
        from telegram_assistant.config import is_kill_switch_active

        status = "🔴 متوقف (kill switch)" if is_kill_switch_active() else "🟢 فعال"
        await update.message.reply_text(f"وضعیت: {status}")

    async def _cmd_kill(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_operator(update):
            return
        activate_kill_switch()
        await update.message.reply_text("⛔ Kill switch فعال شد. ارسال پیام متوقف است.")

    async def _cmd_resume(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_operator(update):
            return
        deactivate_kill_switch()
        await update.message.reply_text("✅ Kill switch غیرفعال شد.")

    async def _cmd_pending(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_operator(update):
            return
        with get_db() as db:
            repo = Repository(db)
            pending = repo.get_pending_approvals()
            if not pending:
                await update.message.reply_text("صف تأیید خالی است.")
                return
            lines = [f"- draft #{item.draft_id} (chat {item.chat_id})" for item in pending]
            await update.message.reply_text("در انتظار تأیید:\n" + "\n".join(lines))

    async def _on_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_operator(update):
            return
        query = update.callback_query
        await query.answer()
        action, draft_id_str = query.data.split(":", 1)
        draft_id = int(draft_id_str)

        if action == "approve":
            await self._handle_approve(query, draft_id)
        elif action == "reject":
            await self._handle_reject(query, draft_id)
        elif action == "edit":
            self._pending_edits[update.effective_user.id] = draft_id
            await query.edit_message_text(
                query.message.text + "\n\n✏️ پاسخ ویرایش‌شده را به این پیام reply کنید."
            )

    async def _handle_approve(self, query, draft_id: int) -> None:
        with get_db() as db:
            repo = Repository(db)
            from telegram_assistant.policy.rate_limiter import RateLimiter

            queue = ApprovalQueue(repo, self._policy_engine)
            draft = await queue.approve(draft_id, actor="operator")
            if not draft:
                await query.edit_message_text("خطا در تأیید.")
                return

        ok = False
        if self._send_approved:
            ok = await self._send_approved(draft_id)
        status = "✅ ارسال شد" if ok else "❌ ارسال مسدود شد"
        await query.edit_message_text(query.message.text + f"\n\n{status}")

    async def _handle_reject(self, query, draft_id: int) -> None:
        with get_db() as db:
            repo = Repository(db)
            queue = ApprovalQueue(repo, self._policy_engine)
            await queue.reject(draft_id, actor="operator")
        await query.edit_message_text(query.message.text + "\n\n❌ رد شد")

    async def _on_edit_reply(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._is_operator(update):
            return
        user_id = update.effective_user.id
        draft_id = self._pending_edits.pop(user_id, None)
        if not draft_id:
            return
        new_text = update.message.text
        with get_db() as db:
            repo = Repository(db)
            queue = ApprovalQueue(repo, self._policy_engine)
            draft = await queue.edit(draft_id, new_text, actor="operator")
        if draft and self._send_approved:
            ok = await self._send_approved(draft_id)
            await update.message.reply_text("✅ ویرایش و ارسال شد" if ok else "❌ ارسال مسدود شد")

    def _is_operator(self, update: Update) -> bool:
        user = update.effective_user
        return user and user.id == self._settings.operator_telegram_user_id
