import logging
import asyncio
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

import httpx
from .api_clients import NobitexClient, ExcoinoClient
from .formatters import format_combined_message
from .charts import generate_price_chart

logger = logging.getLogger(__name__)

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message when the command /start is issued."""
    user = update.effective_user
    await update.message.reply_html(
        rf"سلام {user.mention_html()}! 👋"
        "\nبه ربات قیمت‌دهی خوش آمدید."
        "\nبرای دریافت قیمت لحظه‌ای از دستور /price استفاده کنید."
        "\nبرای دریافت نمودار قیمت از دستور /chart استفاده کنید."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message when the command /help is issued."""
    await update.message.reply_text(
        "دستورات ربات:\n"
        "/price - دریافت قیمت لحظه‌ای\n"
        "/chart - دریافت نمودار قیمت تتر ۳۰ روز اخیر\n"
        "/help - راهنما"
    )

async def price_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send current prices to the user."""
    status_message = await update.message.reply_text("در حال دریافت اطلاعات از صرافی‌ها... ⏳")
    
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
        
        await status_message.delete()
        await update.message.reply_text(
            text=message,
            parse_mode=ParseMode.MARKDOWN_V2
        )

async def chart_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Generate and send price chart."""
    status_message = await update.message.reply_text("در حال دریافت اطلاعات و رسم نمودار... 📊\nلطفا کمی صبر کنید.")
    
    nobitex_client = NobitexClient()
    
    async with httpx.AsyncClient() as client:
        nobitex_data = await nobitex_client.fetch_data(client)
        
        if nobitex_data and "usdt" in nobitex_data:
            usdt = nobitex_data["usdt"]
            times = usdt.history_times
            prices = usdt.history_prices
            
            chart_path = generate_price_chart(times, prices, "USDT/IRT - 30 Days")
            
            await status_message.delete()
            
            if chart_path:
                try:
                    with open(chart_path, 'rb') as photo:
                        await update.message.reply_photo(
                            photo=photo, 
                            caption="نمودار ۳۰ روزه قیمت تتر (USDT) در نوبیتکس"
                        )
                finally:
                    import os
                    if os.path.exists(chart_path):
                        os.remove(chart_path)
            else:
                await update.message.reply_text("متاسفانه در تولید نمودار مشکلی پیش آمد.")
        else:
            await status_message.delete()
            await update.message.reply_text("خطا در دریافت اطلاعات تاریخی از صرافی.")
