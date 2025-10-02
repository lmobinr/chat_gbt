# app.py
"""
Telegram + OpenAI ChatGPT bridge suitable for deployment on Render and receiving Telegram webhooks.

Files included in this single file package (paste into repository):
- app.py            # this file
- requirements.txt  # listed below
- Procfile          # listed below
- README.md         # quick setup notes below

IMPORTANT: Do NOT hardcode API keys. Set these environment variables on Render (or locally):
- TELEGRAM_BOT_TOKEN -> from BotFather
- OPENAI_API_KEY     -> your OpenAI API key
- SECRET_PATH        -> optional secret path token for simple webhook verification

This example uses Flask + requests + OpenAI Python package. It uses simple HTTPS webhook handling:
1) Deploy to Render as a Web Service (Python 3)
2) Set environment variables in Render dashboard
3) After deploy, run Telegram setWebhook to point to https://<your-render-url>/telegram?secret=YOUR_SECRET

Note: This is a minimal example for educational use. Add rate-limiting, error handling, and message queuing for production.
"""

import os
import requests
from flask import Flask, request, jsonify
import openai
import time

# ---- Configuration (from environment variables) ----
TELEGRAM_BOT_TOKEN = os.getenv("8477905167:AAF7ZmAam7XumyFQOGqxz5_MKh-nCiTCAYc")
OPENAI_API_KEY = os.getenv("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")
# A simple shared-secret query param to make sure Telegram can't POST to your endpoint unexpectedly.
WEBHOOK_SECRET = os.getenv("R3nd3rT3l3Bot2025!", "R3nd3rT3l3Bot2025!")
OPENAI_MODEL = os.getenv("gpt-3.5-turbo", "gpt-3.5-turbo")

if not TELEGRAM_BOT_TOKEN or not OPENAI_API_KEY:
    raise RuntimeError("TELEGRAM_BOT_TOKEN and OPENAI_API_KEY must be set as environment variables")

openai.api_key = OPENAI_API_KEY

TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"

app = Flask(__name__)


def call_openai_chat(user_message, system_prompt=None):
    """Call OpenAI ChatCompletion and return assistant text.
    Minimal wrapper using the chat completions endpoint.
    """
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_message})

    # retry logic for transient errors
    for attempt in range(3):
        try:
            resp = openai.ChatCompletion.create(
                model=OPENAI_MODEL,
                messages=messages,
                max_tokens=800,
                temperature=0.7,
            )
            return resp["choices"][0]["message"]["content"].strip()
        except Exception as e:
            print(f"OpenAI call failed (attempt {attempt+1}):", e)
            time.sleep(1 + attempt * 2)
    return "متاسفم؛ در تماس با سرویس هوش مصنوعی مشکل پیش آمد. لطفا بعدا تلاش کنید." 


def send_telegram_message(chat_id, text, reply_to_message_id=None, parse_mode=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
    }
    if reply_to_message_id:
        payload["reply_to_message_id"] = reply_to_message_id
    if parse_mode:
        payload["parse_mode"] = parse_mode

    r = requests.post(f"{TELEGRAM_API_URL}/sendMessage", json=payload, timeout=15)
    try:
        r.raise_for_status()
    except Exception as e:
        print("Failed to send message to Telegram:", r.status_code, r.text)


@app.route("/", methods=["GET"])
def index():
    return "Telegram ↔ OpenAI bridge running.", 200


@app.route("/telegram", methods=["POST"])
def telegram_webhook():
    # Simple verification with query param
    secret = request.args.get("secret")
    if secret != WEBHOOK_SECRET:
        return jsonify({"ok": False, "error": "invalid secret"}), 403

    update = request.get_json(force=True)

    # handle only message updates in this minimal example
    message = update.get("message")
    if not message:
        return jsonify({"ok": True}), 200

    chat_id = message["chat"]["id"]
    text = message.get("text", "").strip()
    message_id = message.get("message_id")

    if not text:
        send_telegram_message(chat_id, "فقط پیام‌های متنی پشتیبانی می‌شوند.", reply_to_message_id=message_id)
        return jsonify({"ok": True}), 200

    # Optionally add a system prompt (e.g., give the bot a persona)
    system_prompt = os.getenv("SYSTEM_PROMPT")

    # Call OpenAI
    reply_text = call_openai_chat(text, system_prompt=system_prompt)

    # Send reply back to Telegram
    send_telegram_message(chat_id, reply_text, reply_to_message_id=message_id)

    return jsonify({"ok": True}), 200


# ---- helper: set webhook via a simple endpoint (optional) ----
@app.route("/set_webhook", methods=["POST"])
def set_webhook():
    # Call this once from a secure environment to set Telegram's webhook to your Render URL
    data = request.get_json(force=True)
    public_url = data.get("url")
    secret = data.get("secret") or WEBHOOK_SECRET
    if not public_url:
        return {"ok": False, "error": "url missing"}, 400

    webhook_url = f"{public_url}/telegram?secret={secret}"
    r = requests.post(f"{TELEGRAM_API_URL}/setWebhook", json={"url": webhook_url})
    return (r.json(), r.status_code)


if __name__ == '__main__':
    # For local dev only. Render uses gunicorn (see Procfile)
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))


# ---------------------- requirements.txt ----------------------
# Flask
# requests
# openai

# Example content for requirements.txt (put in a separate file):
# Flask==2.3.2
# requests==2.32.0
# openai==0.29.2

# ---------------------- Procfile ----------------------
# web: gunicorn app:app

# ---------------------- README quick steps ----------------------
# 1) Push this repository to GitHub
# 2) On Render: New -> Web Service -> Connect repo
#    - Language: Python
#    - Build Command: pip install -r requirements.txt
#    - Start Command: gunicorn app:app
# 3) In Render service settings -> Environment, add:
#    - TELEGRAM_BOT_TOKEN
#    - OPENAI_API_KEY
#    - WEBHOOK_SECRET (any random string)
#    - (optional) SYSTEM_PROMPT
# 4) Deploy. After successful deploy, call:
#    curl -X POST -H "Content-Type: application/json" -d '{"url":"https://your-service.onrender.com"}' https://your-service.onrender.com/set_webhook
#    or call Telegram's setWebhook directly:
#    curl -X POST "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook" -H "Content-Type: application/json" -d '{"url":"https://your-service.onrender.com/telegram?secret=YOUR_SECRET"}'
# 5) Test by messaging your bot on Telegram.
# 6) Monitor logs in Render dashboard.

# ---------------------- Security notes ----------------------
# - Do NOT expose OPENAI_API_KEY or TELEGRAM_BOT_TOKEN in code or repo.
# - For higher throughput, implement message queueing and async handling.
# - Consider using python-telegram-bot or aiogram for advanced features.
