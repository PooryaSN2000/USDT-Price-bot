# Crypto Price Telegram Bot

A Telegram bot for fetching and broadcasting live cryptocurrency prices (USDT, USDC, and Bitcoin) from Nobitex and Excoino, along with 24-hour, 7-day, and 30-day ranges and 30-day price charts.

## Features

- **Live & Historical Stats (Nobitex):** Fetches USDT (`usdt-rls` / `usdtIRT`), USDC (`usdc-rls` / `usdcIRT`), and Bitcoin (`btc-usdt` / `btcusdt`) stats and 30-day high/low ranges.
- **Excoino Integration:** Fetches latest USDT/IRR trade price from Excoino.
- **Interactive Commands (`src/main.py`):**
  - `/start` & `/help`
  - `/price` — Instant price summary
  - `/chart` — 30-day USDT/IRT price chart
- **Scheduled Channel Broadcasts:** Periodically posts formatted MarkdownV2 updates to your Telegram channel.
- **Standalone Script (`botV3.py`):** Lightweight loop-based script for simple channel broadcasting.

## Setup

1. Clone the repository and create a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. Create a `.env` file from the example template and fill in your credentials:
   ```bash
   cp .env.example .env
   ```
   Edit `.env`:
   ```env
   TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
   TELEGRAM_CHANNEL_CHAT_ID=@your_channel_id
   ```

## Running

- **Modular bot (with commands + scheduled channel updates):**
  ```bash
  python -m src.main
  ```

- **Standalone broadcaster (`botV3.py`):**
  ```bash
  python botV3.py
  ```
