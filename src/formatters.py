import jdatetime
import re
from typing import Dict, Optional

from .api_clients import CurrencyStats, ExcoinoStats


def escape_markdown_v2(text: str) -> str:
    """Escapes special characters for Telegram's MarkdownV2 parser."""
    escape_chars = r'\_*[]()~`>#+-=|{}.!-'
    return re.sub(f'([{re.escape(escape_chars)}])', r'\\\1', str(text))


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

    CLOCK, MONEY_BAG = "🕒", "💰"
    DOLLAR_SIGN, BTC_SYMBOL = "💵", "₿"
    
    now_jalali = jdatetime.datetime.now()
    time_str = now_jalali.strftime('%Y/%m/%d %H:%M:%S')
    from .api_clients import convert_to_persian_digits
    time_str = convert_to_persian_digits(time_str)

    message_parts = [f"{CLOCK} {escape_markdown_v2(time_str)}\n\n*\\-\\-\\- قیمت USDT \\(تتر\\) {DOLLAR_SIGN} \\-\\-\\-*\n"]
    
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

    # Use a direct link instead of a mention to avoid parsing issues
    from .config import settings
    channel_id_escaped = escape_markdown_v2(settings.TELEGRAM_CHANNEL_CHAT_ID)
    message_parts.append(f"\n\n[{channel_id_escaped}]")

    return "".join(message_parts)
