"""Telegram quiz setup and per-chat lifecycle."""

from dataclasses import dataclass, field
from threading import RLock
from time import monotonic
from typing import Optional, Tuple

from apscheduler.jobstores.base import JobLookupError
from telegram.ext import Job

from data.quiz import send_quiz
from menus import buttons, game_keyboard


DURATIONS = (30, 60, 120)
DELAYS = (5, 15, 30)


@dataclass
class QuizSession:
    lock: RLock = field(default_factory=RLock)
    scheduled: Optional[Job] = None
    active: Optional[Tuple[int, float]] = None

    def active_message_id(self):
        if self.active and monotonic() < self.active[1]:
            return self.active[0]
        self.active = None
        return None

    def start(self, bot, chat_id, duration):
        message = send_quiz(bot, chat_id, duration)
        self.active = (message.message_id, monotonic() + duration)


def run_scheduled_quiz(context):
    chat_id, duration, session = context.job.context
    with session.lock:
        if session.scheduled != context.job:
            return
        session.scheduled = None
        session.start(context.bot, chat_id, duration)


def launch_quiz(context, chat_id, duration, delay=None):
    session = context.chat_data.setdefault("quiz_session", QuizSession())
    with session.lock:
        if session.scheduled or session.active_message_id() is not None:
            return "A quiz is already running or scheduled in this chat. Use /stop to end it first."

        if delay is None:
            session.start(context.bot, chat_id, duration)
            return "Quiz started."

        session.scheduled = context.job_queue.run_once(
            run_scheduled_quiz, delay * 60, context=(chat_id, duration, session), name=f"quiz:{chat_id}",
            job_kwargs={"misfire_grace_time": None},
        )
        return f"Quiz scheduled in {delay} minutes. Use /stop to cancel it."


def stop_quiz(context, chat_id):
    session = context.chat_data.get("quiz_session")
    if session is not None:
        with session.lock:
            if session.scheduled:
                job = session.scheduled
                session.scheduled = None
                try:
                    job.schedule_removal()
                except JobLookupError:
                    # The scheduler has already handed the job to its worker.
                    # The callback checks the cleared session before publishing.
                    pass
                return "Scheduled quiz cancelled."

            message_id = session.active_message_id()
            if message_id is not None:
                context.bot.stop_poll(chat_id=chat_id, message_id=message_id)
                session.active = None
                return "Quiz stopped."

    return "No quiz is running or scheduled in this chat."


def quiz_callback(update, context):
    query = update.callback_query
    if update.effective_chat is None:
        query.answer("This quiz menu is no longer available.")
        return
    _, action, *parts = query.data.split(":")
    query.answer()

    if action == "stop":
        query.edit_message_text(stop_quiz(context, update.effective_chat.id))
        return

    if action == "pick":
        mode = parts[0]
        keyboard = buttons(
            *((f"{seconds} seconds", f"quiz:duration:{seconds}:{mode}") for seconds in DURATIONS),
            ("Back", "quiz:back:" + mode),
        )
        query.edit_message_text("How long should the quiz stay open?", reply_markup=keyboard)
        return

    if action == "back":
        query.edit_message_text("Choose a game.", reply_markup=game_keyboard(parts[0]))
        return

    duration = int(parts[0])
    if action == "duration" and parts[1] == "setup":
        keyboard = buttons(
            ("Start now", f"quiz:start:{duration}"),
            ("Schedule", f"quiz:delay:{duration}"),
            ("Change duration", "quiz:pick:setup"),
        )
        query.edit_message_text(f"Quiz duration: {duration} seconds. When should it start?", reply_markup=keyboard)
    elif action in ("duration", "delay"):
        keyboard = buttons(
            *((f"In {minutes} minutes", f"quiz:schedule:{duration}:{minutes}") for minutes in DELAYS),
            ("Change duration", "quiz:pick:later"),
        )
        query.edit_message_text("Choose when the quiz should start.", reply_markup=keyboard)
    else:
        delay = int(parts[1]) if action == "schedule" else None
        query.edit_message_text(launch_quiz(context, update.effective_chat.id, duration, delay))


_duration_pattern = "|".join(map(str, DURATIONS))
_delay_pattern = "|".join(map(str, DELAYS))
QUIZ_CALLBACK = (
    r"^quiz:(?:stop|(?:pick|back):(?:setup|later)"
    rf"|duration:(?:{_duration_pattern}):(?:setup|later)"
    rf"|(?:start|delay):(?:{_duration_pattern})|schedule:(?:{_duration_pattern}):(?:{_delay_pattern}))$"
)
