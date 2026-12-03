import importlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def bot(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_API_KEY", "12345:local-test-key")
    return importlib.import_module("bot")


@pytest.fixture
def chat():
    update = SimpleNamespace(message=Mock(), effective_chat=SimpleNamespace(id=101))
    context = SimpleNamespace(chat_data={}, bot=Mock(), job_queue=Mock())
    return update, context


@pytest.mark.parametrize("command", ["start_command", "schedule_games_command"])
def test_setup_commands_offer_a_real_quiz_choice(bot, chat, command):
    update, context = chat

    getattr(bot, command)(update, context)

    markup = update.message.reply_text.call_args.kwargs["reply_markup"]
    assert markup.inline_keyboard[0][0].text == "Quiz"


@pytest.fixture
def dispatcher(bot, monkeypatch):
    from queue import Queue
    from telegram.ext import Dispatcher, JobQueue

    telegram = Mock(username="local_quiz_bot", defaults=None)
    telegram.send_poll.return_value = SimpleNamespace(message_id=444)
    jobs = JobQueue()
    incoming = Dispatcher(telegram, Queue(), job_queue=jobs)
    jobs.set_dispatcher(incoming)
    monkeypatch.setattr(bot, "Updater", Mock(return_value=SimpleNamespace(
        dispatcher=incoming, start_polling=Mock(), idle=Mock(),
    )))
    bot.handler()
    return incoming


def receive(dispatcher, text=None, callback=None, chat_id=101):
    from telegram import Update

    chat = {"id": chat_id, "type": "group", "title": "Local test"}
    sender = {"id": 77, "is_bot": False, "first_name": "Tester"}
    message = {"message_id": 12, "date": 1700000000, "chat": chat, "from": sender}
    payload = {"update_id": 134}
    if text is not None:
        message.update(text=text, entities=[{"type": "bot_command", "offset": 0, "length": len(text)}])
        payload["message"] = message
    else:
        payload["callback_query"] = {
            "id": "local-callback", "from": sender, "chat_instance": "local",
            "message": message, "data": callback,
        }

    dispatcher.process_update(Update.de_json(payload, dispatcher.bot))


def click(dispatcher, label, command_response=False, chat_id=101):
    call = dispatcher.bot.send_message if command_response else dispatcher.bot.edit_message_text
    keyboard = call.call_args.kwargs["reply_markup"]
    button = next(button for row in keyboard.inline_keyboard for button in row if button.text == label)
    receive(dispatcher, callback=button.callback_data, chat_id=chat_id)


def test_start_dispatches_quiz_poll_with_selected_duration_and_stops(dispatcher):
    receive(dispatcher, text="/start")
    click(dispatcher, "Quiz", command_response=True)
    click(dispatcher, "60 seconds")
    click(dispatcher, "Start now")

    dispatcher.bot.send_poll.assert_called_once()
    poll = dispatcher.bot.send_poll.call_args.kwargs
    assert poll["chat_id"] == 101
    assert poll["type"] == "quiz"
    assert poll["open_period"] == 60
    assert poll["options"][poll["correct_option_id"]] == "Six"

    receive(dispatcher, callback="quiz:start:60")
    dispatcher.bot.send_poll.assert_called_once()

    receive(dispatcher, text="/stop")
    dispatcher.bot.stop_poll.assert_called_once_with(chat_id=101, message_id=444)
    assert dispatcher.bot.send_message.call_args.kwargs["text"] == "Quiz stopped."


def test_schedule_waits_then_publishes_once_without_routing_to_another_chat(dispatcher):
    receive(dispatcher, text="/schedule")
    click(dispatcher, "Quiz", command_response=True)
    click(dispatcher, "30 seconds")
    click(dispatcher, "In 15 minutes")

    dispatcher.bot.send_poll.assert_not_called()
    jobs = dispatcher.job_queue.get_jobs_by_name("quiz:101")
    assert len(jobs) == 1
    job = jobs[0]
    assert job.context[:2] == (101, 30)
    assert "15 minutes" in dispatcher.bot.edit_message_text.call_args.kwargs["text"]

    receive(dispatcher, text="/stop", chat_id=102)
    assert dispatcher.job_queue.get_jobs_by_name("quiz:101") == (job,)
    job.run(dispatcher)
    job.run(dispatcher)

    dispatcher.bot.send_poll.assert_called_once()
    assert dispatcher.bot.send_poll.call_args.kwargs["chat_id"] == 101
    assert dispatcher.bot.send_poll.call_args.kwargs["open_period"] == 30


def test_cancel_prevents_scheduled_callback_from_publishing(dispatcher):
    receive(dispatcher, callback="quiz:schedule:120:5")
    job = dispatcher.job_queue.get_jobs_by_name("quiz:101")[0]
    receive(dispatcher, callback="quiz:stop")
    assert not dispatcher.job_queue.get_jobs_by_name("quiz:101")
    assert dispatcher.bot.edit_message_text.call_args.kwargs["text"] == "Scheduled quiz cancelled."

    job.run(dispatcher)
    dispatcher.bot.send_poll.assert_not_called()


def test_invalid_duration_or_delay_cannot_launch_a_quiz(dispatcher):
    for data in ("quiz:start:3", "quiz:schedule:60:0", "quiz:schedule:60:5:extra"):
        receive(dispatcher, callback=data)
    dispatcher.bot.send_poll.assert_not_called()
    assert not dispatcher.job_queue.jobs()


def test_cancels_a_dequeued_job_before_it_can_publish(dispatcher):
    receive(dispatcher, callback="quiz:schedule:120:5")
    job = dispatcher.job_queue.get_jobs_by_name("quiz:101")[0]
    job.job.remove()

    receive(dispatcher, text="/stop")
    assert dispatcher.bot.send_message.call_args.kwargs["text"] == "Scheduled quiz cancelled."
    job.run(dispatcher)
    dispatcher.bot.send_poll.assert_not_called()


def test_scheduler_runs_a_quiz_at_its_trigger_time(dispatcher):
    from datetime import datetime, timedelta, timezone
    from threading import Event

    from apscheduler.events import EVENT_JOB_REMOVED

    fired = Event()
    removed = Event()
    dispatcher.bot.send_poll.side_effect = lambda **kwargs: (
        fired.set() or SimpleNamespace(message_id=444)
    )
    receive(dispatcher, callback="quiz:schedule:120:5")
    job = dispatcher.job_queue.get_jobs_by_name("quiz:101")[0]
    now = datetime.now(timezone.utc)
    remaining = job.job.trigger.run_date - now
    assert 295 <= remaining.total_seconds() <= 300
    dispatcher.job_queue.scheduler.add_listener(lambda event: removed.set(), EVENT_JOB_REMOVED)
    job.job.reschedule(trigger="date", run_date=now + timedelta(milliseconds=100))
    dispatcher.job_queue.start()
    try:
        assert fired.wait(timeout=5), "The registered JobQueue callback did not publish the quiz"
        assert removed.wait(timeout=5), "The one-shot job was not removed from the scheduler"
    finally:
        dispatcher.job_queue.stop()
    dispatcher.bot.send_poll.assert_called_once()
    assert dispatcher.bot.send_poll.call_args.kwargs["open_period"] == 120
