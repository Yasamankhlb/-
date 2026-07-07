#!/usr/bin/env python3
"""One-time Telethon login to generate TELEGRAM_SESSION_STRING."""

import asyncio
import os
import sys

from telethon import TelegramClient
from telethon.sessions import StringSession


async def main() -> None:
    api_id = os.getenv("TELEGRAM_API_ID")
    api_hash = os.getenv("TELEGRAM_API_HASH")
    if not api_id or not api_hash:
        print("Set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env first.")
        sys.exit(1)

    client = TelegramClient(StringSession(), int(api_id), api_hash)
    await client.connect()
    if not await client.is_user_authorized():
        phone = input("Phone number (international format): ").strip()
        await client.send_code_request(phone)
        code = input("Login code from Telegram: ").strip()
        try:
            await client.sign_in(phone, code)
        except Exception:
            password = input("2FA password: ").strip()
            await client.sign_in(password=password)

    session_string = client.session.save()
    print("\nAdd this to your .env file:\n")
    print(f"TELEGRAM_SESSION_STRING={session_string}")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
