from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def buttons(*items):
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data=data)] for label, data in items])


def game_keyboard(mode):
    return buttons(("Quiz", "quiz:pick:" + mode))


main_menu_keyboard = buttons(
    ("Set up a game", "quiz:pick:setup"),
    ("Schedule a game", "quiz:pick:later"),
    ("Stop or cancel a quiz", "quiz:stop"),
)
