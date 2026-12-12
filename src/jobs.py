import logging
import asyncio
import httpx
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from .config import settings
from .api_clients import NobitexClient, ExcoinoClient
from .formatters import format_combined_message
from .charts import generate_price_chart

logger = logging.getLogger(__name__)

async def fetch_and_send_prices(context: ContextTypes.DEFAULT_TYPE):
    """Job to fetch prices and send to the channel."""
    logger.info("--- Running periodic price fetch job ---")
    
    nobitex_client = NobitexClient()
    excoino_client = ExcoinoClient()
    
    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(
            nobitex_client.fetch_data(client),
            excoino_client.fetch_data(client),
            return_exceptions=True
        )

        nobitex_data, excoino_data = results
        
        if isinstance(nobitex_data, Exception):
            logger.error(f"Nobitex fetch failed: {nobitex_data}")
            nobitex_data = None
        if isinstance(excoino_data, Exception):
            logger.error(f"Excoino fetch failed: {excoino_data}")
            excoino_data = None
            
        message = format_combined_message(nobitex_data, excoino_data)
        
        # Optional: we can also generate a chart and send it alongside the message to the channel
        # For now, let's keep it simple and just send the text, or send chart if it's USDT
        
        try:
            await context.bot.send_message(
                chat_id=settings.TELEGRAM_CHANNEL_CHAT_ID,
                text=message,
                parse_mode=ParseMode.MARKDOWN_V2
            )
            logger.info("Periodic Telegram message sent successfully to channel.")
        except Exception as e:
            logger.error(f"Failed to send periodic message to channel: {e}")
