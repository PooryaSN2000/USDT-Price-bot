import asyncio
import logging
import os
import re # ### CHANGE ###: Import the regular expression module
import time
from dataclasses import dataclass
from typing import Dict, Optional

import httpx
import jdatetime
from telegram import Bot
from telegram.constants import ParseMode # ### CHANGE ###: Import ParseMode for clarity
from telegram.error import TelegramError

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# --- Configuration ---
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', 'YOUR_FALLBACK_TELEGRAM_BOT_TOKEN')
TELEGRAM_CHANNEL_CHAT_ID = os.getenv('TELEGRAM_CHANNEL_CHAT_ID', '@YOUR_FALLBACK_CHANNEL_ID')


# --- API and App settings ---
# ... (rest of the config is the same)
NOBITEX_STATS_URL = "https://apiv2.nobitex.ir/market/stats?srcCurrency=usdt,btc,usdc&dstCurrency=rls,usdt"
NOBITEX_HISTORY_URL = "https://apiv2.nobitex.ir/market/udf/history"
EXCOINO_TRADES_URL = "https://user-api.excoino.com/v2/trades/USDT-IRR"

API_TIMEOUT_SECONDS = 15
LOOP_SLEEP_SECONDS = 300

# --- Setup Logging ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
# ### CHANGE ###: Quieter logging for httpx to reduce noise
logging.getLogger("httpx").setLevel(logging.WARNING)


# --- Data Structures ---
# ... (dataclasses are the same)
@dataclass
class CurrencyStats:
    latest: str
    day_low: str
    day_high: str
    day_change: str
    weekly_low: str
    weekly_high: str
    monthly_low: str
    monthly_high: str

@dataclass
class ExcoinoStats:
    latest_price: str


# --- Helper Functions ---
def convert_to_persian_digits(text: str) -> str:
    persian_digits = {'0': '۰', '1': '۱', '2': '۲', '3': '۳', '4': '۴',
                      '5': '۵', '6': '۶', '7': '۷', '8': '۸', '9': '۹'}
    return "".join(persian_digits.get(char, char) for char in str(text))

# ### CHANGE ###: Add a helper function to escape MarkdownV2 characters
def escape_markdown_v2(text: str) -> str:
    """Escapes special characters for Telegram's MarkdownV2 parser."""
    escape_chars = r'\_*[]()~`>#+-=|{}.!-'  # Added dash at the end
    return re.sub(f'([{re.escape(escape_chars)}])', r'\\\1', text)

# --- Core Logic: API Fetching Functions ---
# These functions remain the same as before. I'm omitting them for brevity.
# Just copy paste the `fetch_nobitex_data` and `fetch_excoino_data` functions from the previous code block.
NOBITEX_MARKETS = (
    ("usdt", "usdt-rls", "usdtIRT", 10.0),
    ("usdc", "usdc-rls", "usdcIRT", 10.0),
    ("btc", "btc-usdt", "btcusdt", 1.0),
)


def _extract_history(hist_res) -> tuple[list, list]:
    """Extracts high and low arrays from a Nobitex UDF history response."""
    if isinstance(hist_res, httpx.Response) and hist_res.status_code == 200:
        data = hist_res.json()
        if data.get("s") == "ok":
            return data.get("h", []), data.get("l", [])
    return [], []


def _build_currency_stats(stat_data: dict, hist_res, stats_divisor: float = 1.0) -> CurrencyStats:
    """Builds a CurrencyStats instance from Nobitex stats and UDF history responses."""
    hist_high, hist_low = _extract_history(hist_res)
    return CurrencyStats(
        latest=convert_to_persian_digits('{:,.0f}'.format(float(stat_data.get("latest", 0)) / stats_divisor)),
        day_low=convert_to_persian_digits('{:,.0f}'.format(float(stat_data.get("dayLow", 0)) / stats_divisor)),
        day_high=convert_to_persian_digits('{:,.0f}'.format(float(stat_data.get("dayHigh", 0)) / stats_divisor)),
        day_change=stat_data.get("dayChange", "0"),
        weekly_low=convert_to_persian_digits('{:,.0f}'.format(min(hist_low[-7:]))) if hist_low else "N/A",
        weekly_high=convert_to_persian_digits('{:,.0f}'.format(max(hist_high[-7:]))) if hist_high else "N/A",
        monthly_low=convert_to_persian_digits('{:,.0f}'.format(min(hist_low))) if hist_low else "N/A",
        monthly_high=convert_to_persian_digits('{:,.0f}'.format(max(hist_high))) if hist_high else "N/A",
    )


async def fetch_nobitex_data(client: httpx.AsyncClient) -> Optional[Dict[str, CurrencyStats]]:
    """Fetches and processes all required data from the Nobitex API."""
    try:
        # 1. Fetch current stats (USDT, USDC & BTC)
        stats_response = await client.get(NOBITEX_STATS_URL, timeout=API_TIMEOUT_SECONDS)
        stats_response.raise_for_status()
        stats_data = stats_response.json()

        if stats_data.get("status") != "ok":
            logging.warning("Nobitex stats API status not 'ok'. Response: %s", stats_data)
            return None

        stats = stats_data.get("stats", {})
        active_markets = [
            (key, stats[stat_key], hist_symbol, divisor)
            for key, stat_key, hist_symbol, divisor in NOBITEX_MARKETS
            if stats.get(stat_key)
        ]

        # 2. Fetch historical data concurrently
        end_time = int(time.time())
        one_month_ago = end_time - (30 * 24 * 60 * 60)

        history_tasks = [
            client.get(
                f"{NOBITEX_HISTORY_URL}?symbol={hist_symbol}&resolution=D&from={one_month_ago}&to={end_time}",
                timeout=API_TIMEOUT_SECONDS,
            )
            for _, _, hist_symbol, _ in active_markets
        ]
        history_responses = await asyncio.gather(*history_tasks, return_exceptions=True)

        # 3. Compile stats into dataclasses
        result = {
            key: _build_currency_stats(stat_data, hist_res, stats_divisor=divisor)
            for (key, stat_data, _, divisor), hist_res in zip(active_markets, history_responses)
        }
        logging.info("Successfully fetched and processed data from Nobitex.")
        return result
    except httpx.RequestError as e:
        logging.error("HTTP request to Nobitex API failed: %s", e)
        return None
    except Exception as e:
        logging.error("An unexpected error occurred during Nobitex fetch: %s", e)
        return None

async def fetch_excoino_data(client: httpx.AsyncClient) -> Optional[ExcoinoStats]:
    """Fetches and processes trade data from the Excoino API."""
    try:
        response = await client.get(EXCOINO_TRADES_URL, timeout=API_TIMEOUT_SECONDS)
        response.raise_for_status()
        data = response.json()
        if data.get("status") == "ok" and "trades" in data and data["trades"]:
            latest_price = float(data["trades"][0]["price"])
            # Convert from rial to toman by dividing by 10
            latest_price_toman = latest_price / 10
            stats = ExcoinoStats(
                latest_price=convert_to_persian_digits(f"{latest_price_toman:,.0f}")
            )
            logging.info("Successfully fetched and processed data from Excoino.")
            return stats
        else:
            logging.warning("Excoino API status not 'ok' or 'trades' key missing. Response: %s", data)
            return None
    except httpx.RequestError as e:
        logging.error("HTTP request to Excoino API failed: %s", e)
        return None
    except Exception as e:
        logging.error("An unexpected error occurred during Excoino fetch: %s", e)
        return None


# --- Message Formatting and Sending ---

def _format_nobitex_section(stats: CurrencyStats, source_label: str, unit: str) -> str:
    """Formats a Nobitex currency stats block in MarkdownV2."""
    ARROW_UP, ARROW_DOWN = "▲", "▼"
    ARROW_UP_C, ARROW_DOWN_C = "📈", "📉"
    MONEY_BAG = "💰"

    try:
        day_change_float = float(stats.day_change)
        change_emoji = ARROW_UP_C if day_change_float >= 0 else ARROW_DOWN_C
    except ValueError:
        change_emoji = ""

    return (
        f"🔵 *{source_label}*\n"
        f"{MONEY_BAG} قیمت لحظه‌ای: *{escape_markdown_v2(stats.latest)} {unit}*\n"
        f"{change_emoji} تغییر ۲۴ ساعت: %{escape_markdown_v2(stats.day_change)}\n"
        f" {ARROW_DOWN} {escape_markdown_v2(stats.day_low)} / {ARROW_UP} {escape_markdown_v2(stats.day_high)} \\(۲۴ ساعت\\)\n"
        f" {ARROW_DOWN} {escape_markdown_v2(stats.weekly_low)} / {ARROW_UP} {escape_markdown_v2(stats.weekly_high)} \\(۷ روز\\)\n"
        f" {ARROW_DOWN} {escape_markdown_v2(stats.monthly_low)} / {ARROW_UP} {escape_markdown_v2(stats.monthly_high)} \\(۳۰ روز\\)\n"
    )


def format_combined_message(
    nobitex_data: Optional[Dict[str, CurrencyStats]],
    excoino_data: Optional[ExcoinoStats]
) -> str:
    """Formats all fetched stats into a single user-friendly Telegram message."""
    if not nobitex_data and not excoino_data:
        return "اشکال در دریافت اطلاعات از هر دو صرافی\\. لطفا بعدا تلاش کنید\\."

    # Emojis
    CLOCK, MONEY_BAG = "🕒", "💰"
    DOLLAR_SIGN, BTC_SYMBOL = "💵", "₿"
    
    now_jalali = jdatetime.datetime.now()
    time_str = convert_to_persian_digits(now_jalali.strftime('%Y/%m/%d %H:%M:%S'))

    # Fixed: Escape the dashes in static text
    message_parts = [f"{CLOCK} {escape_markdown_v2(time_str)}\n\n*\\-\\-\\- قیمت USDT \\(دلار\\) {DOLLAR_SIGN} \\-\\-\\-*\n"]
    
    if nobitex_data and "usdt" in nobitex_data:
        message_parts.append(_format_nobitex_section(nobitex_data["usdt"], "نوبیتکس", "تومان"))
    
    if excoino_data:
        message_parts.append(
            f"\n🟠 *اکسکوینـــو*\n"
            f"{MONEY_BAG} آخرین معامله: *{escape_markdown_v2(excoino_data.latest_price)} تومان*\n"
        )

    if nobitex_data and "usdc" in nobitex_data:
        message_parts.append(f"\n\n*\\-\\-\\- قیمت USDC \\(یو‌اس‌دی کوین\\) {DOLLAR_SIGN} \\-\\-\\-*\n")
        message_parts.append(_format_nobitex_section(nobitex_data["usdc"], "نوبیتکس", "تومان"))
    
    if nobitex_data and "btc" in nobitex_data:
        message_parts.append(f"\n\n*\\-\\-\\- قیمت Bitcoin {BTC_SYMBOL} \\-\\-\\-*\n")
        message_parts.append(_format_nobitex_section(nobitex_data["btc"], "نوبیتکس \\(USDT\\)", "دلار"))

    channel_id_escaped = escape_markdown_v2(TELEGRAM_CHANNEL_CHAT_ID)
    message_parts.append(f"\n\n[{channel_id_escaped}]")

    return "".join(message_parts)

async def send_telegram_message(bot: Bot, message: str):
    """Sends a message to the configured Telegram channel."""
    try:
        # ### CHANGE ###: Use the correct ParseMode.MARKDOWN_V2
        await bot.send_message(
            chat_id=TELEGRAM_CHANNEL_CHAT_ID, 
            text=message, 
            parse_mode=ParseMode.MARKDOWN_V2
        )
        logging.info("Telegram message sent successfully!")
    except TelegramError as e:
        logging.error("Failed to send Telegram message: %s", e)


# --- Main Application Loop ---
# This function remains the same. Copy it from the previous block.
async def main():
    """The main entry point for the application."""
    if 'YOUR_FALLBACK' in TELEGRAM_BOT_TOKEN or 'YOUR_FALLBACK' in TELEGRAM_CHANNEL_CHAT_ID:
        logging.critical("TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_CHAT_ID must be set!")
        return

    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    
    async with httpx.AsyncClient() as client:
        while True:
            logging.info("--- Starting new fetch cycle ---")
            
            results = await asyncio.gather(
                fetch_nobitex_data(client),
                fetch_excoino_data(client),
                return_exceptions=True
            )

            nobitex_data, excoino_data = results
            
            if isinstance(nobitex_data, Exception):
                logging.error(f"Nobitex fetch failed with exception: {nobitex_data}")
                nobitex_data = None
            if isinstance(excoino_data, Exception):
                logging.error(f"Excoino fetch failed with exception: {excoino_data}")
                excoino_data = None
            
            message = format_combined_message(nobitex_data, excoino_data)
            await send_telegram_message(bot, message)

            logging.info("Cycle complete. Sleeping for %d seconds...", LOOP_SLEEP_SECONDS)
            await asyncio.sleep(LOOP_SLEEP_SECONDS)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Bot stopped by user.")
