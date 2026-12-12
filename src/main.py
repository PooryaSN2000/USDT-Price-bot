import logging
import asyncio
from telegram import Update
from telegram.ext import Application, CommandHandler
from .config import settings
from .bot_handlers import start_command, help_command, price_command, chart_command
from .jobs import fetch_and_send_prices

# Setup logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def main():
    if not settings.TELEGRAM_BOT_TOKEN or settings.TELEGRAM_BOT_TOKEN == 'your_telegram_bot_token_here':
        logger.critical("TELEGRAM_BOT_TOKEN is not set properly in .env file!")
        return
        
    if not settings.TELEGRAM_CHANNEL_CHAT_ID or settings.TELEGRAM_CHANNEL_CHAT_ID == '@your_channel_id':
        logger.critical("TELEGRAM_CHANNEL_CHAT_ID is not set properly in .env file!")
        return

    # Create the Application and pass it your bot's token.
    application = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()

    # on different commands - answer in Telegram
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("price", price_command))
    application.add_handler(CommandHandler("chart", chart_command))

    # Get the job queue to schedule periodic tasks
    job_queue = application.job_queue
    
    # Run the job immediately once, then schedule it
    job_queue.run_once(fetch_and_send_prices, 1)
    job_queue.run_repeating(fetch_and_send_prices, interval=settings.UPDATE_INTERVAL_SECONDS, first=settings.UPDATE_INTERVAL_SECONDS)

    logger.info("Bot is starting...")
    
    # Run the bot until the user presses Ctrl-C
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
