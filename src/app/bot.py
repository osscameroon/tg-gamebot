import logging
import platform

from telegram.ext import Updater, CommandHandler, MessageHandler, Filters, CallbackContext, CallbackQueryHandler
from telegram.update import Update

from constants import BOT_API_KEY, BOT_NAME
from game_setup import QUIZ_CALLBACK, quiz_callback, stop_quiz
from menus import game_keyboard, main_menu_keyboard


def start_command(update: Update, context: CallbackContext) -> None:
    """Send a message when the command /start is issued."""
    update.message.reply_text("Choose a game to set up.", reply_markup=game_keyboard("setup"))


def about_command(update: Update, context: CallbackContext) -> None:
    """Display information about the bot."""
    update.message.reply_text(
        f'BOT NAME: {BOT_NAME} \n BOT VERSION: 1.0 \n BOT PLATFORM: {platform.system()} is a quizbot designed to make the community interactive 😂 have fun while developing your skills')


def list_games_command(update: Update, context: CallbackContext):
    """Display a list of available games."""
    start_command(update, context)


# Display leaderboard
def leaderboard_command(update: Update, context: CallbackContext) -> None:
    """Shows the leaderboard."""
    update.message.reply_text("Leaderboard is not implemented yet")


def stop_command(update: Update, context: CallbackContext) -> None:
    """Stop the ongoing game."""
    update.message.reply_text(stop_quiz(context, update.effective_chat.id))


def schedule_games_command(update: Update, context: CallbackContext) -> None:
    """Schedules a game."""
    update.message.reply_text("Choose a game to schedule.", reply_markup=game_keyboard("later"))


def pause_command(update: Update, context: CallbackContext) -> None:
    update.message.reply_text("Telegram quiz polls cannot be paused. Use /stop to end the quiz.")


def resume_command(update: Update, context: CallbackContext) -> None:
    update.message.reply_text("Telegram quiz polls cannot be resumed. Use /start to set up a new quiz.")


def menu_command(update: Update, context: CallbackContext) -> None:
    """Shows the main menu."""
    update.message.reply_text("Choose a game action.", reply_markup=main_menu_keyboard)


def help_command(update: Update, context: CallbackContext):
    """Send a message when the command /help is issued."""
    commands = {
        'About': 'Display information about the bot \nPress',
        'Help': 'display help comands \nPress',
        'Games': 'display a list of available games \nPress',
        'Menu': 'open the game actions \nPress',
        'Leaderboard': 'display the leaderboard \nPress',
        'Schedule': 'schedules games \nPress',
        'Start': 'Start a game \nPress',
        'Pause': 'pause ongoing game \nPress',
        'Resume': 'resume paused game \nPress',
        'Stop': 'stop game \nPress',
    }
    reply = 'OSSCAMEROON QUIZBOT HELP!:\n=====================\n'
    # format the help commands as type buttons
    for command in commands:
        reply += f'To {commands[command]} : \t /{command.lower()}\n\n'
    update.message.reply_text(reply)


def oss_bot_error(update: Update, context: CallbackContext):
    """Log Errors caused by Updates."""
    logging.warning('Update "%s" caused error "%s"', update, context.error)


def oss_bot_text(update: Update, context: CallbackContext):
    """Handle text messages."""
    text_received = update.message.text
    update.message.reply_text(f'You said: {text_received}')


def handler():
    """Entry point for the bot."""
    updater = Updater(BOT_API_KEY, use_context=True)
    dispatcher = updater.dispatcher

    # create handlers for all functions above
    dispatcher.add_handler(CommandHandler('start', start_command))
    dispatcher.add_handler(CommandHandler('about', about_command))
    dispatcher.add_handler(CommandHandler('games', list_games_command))
    dispatcher.add_handler(CommandHandler('leaderboard', leaderboard_command))
    dispatcher.add_handler(CommandHandler('schedule', schedule_games_command))
    dispatcher.add_handler(CommandHandler('stop', stop_command))
    dispatcher.add_handler(CommandHandler('pause', pause_command))
    dispatcher.add_handler(CommandHandler('resume', resume_command))
    dispatcher.add_handler(CommandHandler('help', help_command))
    dispatcher.add_handler(CommandHandler('menu', menu_command))

    dispatcher.add_handler(CommandHandler('menu_test', menu_command))
    dispatcher.add_handler(CallbackQueryHandler(quiz_callback, pattern=QUIZ_CALLBACK))

    dispatcher.add_handler(MessageHandler(Filters.text, oss_bot_text))
    dispatcher.add_error_handler(oss_bot_error)

    # run til infinity
    updater.start_polling()

    updater.idle()
