import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Dict, Optional

import httpx

from .config import settings

logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)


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
    
    # Store raw values for charts if needed
    history_times: list = None
    history_prices: list = None


@dataclass
class ExcoinoStats:
    latest_price: str


def convert_to_persian_digits(text: str) -> str:
    persian_digits = {'0': '۰', '1': '۱', '2': '۲', '3': '۳', '4': '۴',
                      '5': '۵', '6': '۶', '7': '۷', '8': '۸', '9': '۹'}
    return "".join(persian_digits.get(char, char) for char in str(text))


def _extract_history(hist_res) -> tuple[list, list, list, list]:
    """Extracts high, low, time, and close arrays from a Nobitex UDF history response."""
    if isinstance(hist_res, httpx.Response) and hist_res.status_code == 200:
        data = hist_res.json()
        if data.get("s") == "ok":
            return (
                data.get("h", []),
                data.get("l", []),
                data.get("t", []),
                data.get("c", []),
            )
    return [], [], [], []


def _build_currency_stats(
    stat_data: dict,
    hist_res,
    stats_divisor: float = 1.0,
) -> CurrencyStats:
    """Builds a CurrencyStats instance from Nobitex stats and UDF history responses."""
    hist_high, hist_low, hist_t, hist_c = _extract_history(hist_res)

    return CurrencyStats(
        latest=convert_to_persian_digits("{:,.0f}".format(float(stat_data.get("latest", 0)) / stats_divisor)),
        day_low=convert_to_persian_digits("{:,.0f}".format(float(stat_data.get("dayLow", 0)) / stats_divisor)),
        day_high=convert_to_persian_digits("{:,.0f}".format(float(stat_data.get("dayHigh", 0)) / stats_divisor)),
        day_change=stat_data.get("dayChange", "0"),
        weekly_low=convert_to_persian_digits("{:,.0f}".format(min(hist_low[-7:]))) if hist_low else "N/A",
        weekly_high=convert_to_persian_digits("{:,.0f}".format(max(hist_high[-7:]))) if hist_high else "N/A",
        monthly_low=convert_to_persian_digits("{:,.0f}".format(min(hist_low))) if hist_low else "N/A",
        monthly_high=convert_to_persian_digits("{:,.0f}".format(max(hist_high))) if hist_high else "N/A",
        history_times=hist_t,
        history_prices=hist_c,
    )


class NobitexClient:
    MARKETS = (
        ("usdt", "usdt-rls", "usdtIRT", 10.0),
        ("usdc", "usdc-rls", "usdcIRT", 10.0),
        ("btc", "btc-usdt", "btcusdt", 1.0),
    )

    def __init__(self):
        self.stats_url = settings.NOBITEX_STATS_URL
        self.history_url = settings.NOBITEX_HISTORY_URL
        self.timeout = settings.API_TIMEOUT_SECONDS

    async def fetch_data(self, client: httpx.AsyncClient) -> Optional[Dict[str, CurrencyStats]]:
        try:
            stats_response = await client.get(self.stats_url, timeout=self.timeout)
            stats_response.raise_for_status()
            stats_data = stats_response.json()

            if stats_data.get("status") != "ok":
                logger.warning("Nobitex stats API status not 'ok'. Response: %s", stats_data)
                return None

            stats = stats_data.get("stats", {})
            active_markets = [
                (key, stats[stat_key], hist_symbol, divisor)
                for key, stat_key, hist_symbol, divisor in self.MARKETS
                if stats.get(stat_key)
            ]

            end_time = int(time.time())
            one_month_ago = end_time - (30 * 24 * 60 * 60)

            history_tasks = [
                client.get(
                    f"{self.history_url}?symbol={hist_symbol}&resolution=D&from={one_month_ago}&to={end_time}",
                    timeout=self.timeout,
                )
                for _, _, hist_symbol, _ in active_markets
            ]
            history_responses = await asyncio.gather(*history_tasks, return_exceptions=True)

            result = {
                key: _build_currency_stats(stat_data, hist_res, stats_divisor=divisor)
                for (key, stat_data, _, divisor), hist_res in zip(active_markets, history_responses)
            }
            logger.info("Successfully fetched and processed data from Nobitex.")
            return result
        except httpx.RequestError as e:
            logger.error("HTTP request to Nobitex API failed: %s", e)
            return None
        except Exception as e:
            logger.error("An unexpected error occurred during Nobitex fetch: %s", e)
            return None


class ExcoinoClient:
    def __init__(self):
        self.trades_url = settings.EXCOINO_TRADES_URL
        self.timeout = settings.API_TIMEOUT_SECONDS

    async def fetch_data(self, client: httpx.AsyncClient) -> Optional[ExcoinoStats]:
        try:
            response = await client.get(self.trades_url, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            if data.get("status") == "ok" and "trades" in data and data["trades"]:
                latest_price = float(data["trades"][0]["price"])
                latest_price_toman = latest_price / 10
                stats = ExcoinoStats(
                    latest_price=convert_to_persian_digits(f"{latest_price_toman:,.0f}")
                )
                logger.info("Successfully fetched and processed data from Excoino.")
                return stats
            else:
                logger.warning("Excoino API status not 'ok' or 'trades' key missing. Response: %s", data)
                return None
        except httpx.RequestError as e:
            logger.error("HTTP request to Excoino API failed: %s", e)
            return None
        except Exception as e:
            logger.error("An unexpected error occurred during Excoino fetch: %s", e)
            return None
