from telegram import Poll


def send_quiz(bot, chat_id, duration):
    return bot.send_poll(
        chat_id=chat_id,
        question="How many sides does a hexagon have?",
        options=["Five", "Six", "Seven"],
        type=Poll.QUIZ,
        correct_option_id=1,
        open_period=duration,
    )
