import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    TELEGRAM_BOT_TOKEN: str
    TELEGRAM_CHANNEL_CHAT_ID: str

    NOBITEX_STATS_URL: str = "https://apiv2.nobitex.ir/market/stats?srcCurrency=usdt,btc,usdc&dstCurrency=rls,usdt"
    NOBITEX_HISTORY_URL: str = "https://apiv2.nobitex.ir/market/udf/history"
    EXCOINO_TRADES_URL: str = "https://user-api.excoino.com/v2/trades/USDT-IRR"
    
    API_TIMEOUT_SECONDS: int = 15
    UPDATE_INTERVAL_SECONDS: int = 300  # 5 minutes by default

    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

settings = Settings()
