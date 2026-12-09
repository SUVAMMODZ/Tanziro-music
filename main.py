import os
import asyncio
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from dotenv import load_dotenv
load_dotenv()

# ---------- FIX: Pyrogram Error Patch ----------
import pyrogram.errors
if not hasattr(pyrogram.errors, "GroupcallForbidden"):
    pyrogram.errors.GroupcallForbidden = type("GroupcallForbidden", (Exception,), {})
# ------------------------------------------------

from pyrogram import Client, filters
from pyrogram.types import Message
from pytgcalls import PyTgCalls
from pytgcalls.types import MediaStream, Update
from pytgcalls import filters as call_filters
from pytgcalls.exceptions import NoActiveGroupCall

# ---------- Logging ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ---------- Config ----------
API_ID = int(os.environ.get("API_ID", "0"))
API_HASH = os.environ.get("API_HASH", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
SESSION_STRING = os.environ.get("SESSION_STRING", "")

if not all([API_ID, API_HASH, BOT_TOKEN, SESSION_STRING]):
    raise RuntimeError("❌ Environment variables set karein!")

DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# ---------- Clients ----------
bot = Client(
    "VC_Player_Bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
    in_memory=True,
)

user = Client(
    "VC_Player_Assistant",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=SESSION_STRING,
    in_memory=True,
)

call = PyTgCalls(user)
playing_files: dict = {}

# ==========================================
# 🔍 TEST LOGGER (Check karne ke liye ki msg aa raha hai ya nahi)
@bot.on_message(filters.all)
async def catch_all_handler(client: Client, message: Message):
    logger.info(f"🟢 RECEIVED MESSAGE: {message.text} | From: {message.from_user.first_name if message.from_user else 'Unknown'}")
# ==========================================

# ---------- Helpers ----------
async def resolve_chat_id(link_or_id: str) -> int:
    link_or_id = link_or_id.strip()
    if link_or_id.startswith(("https://t.me/", "t.me/", "@")):
        try:
            chat = await user.get_chat(link_or_id)
        except Exception as e:
            raise ValueError(f"Chat resolve nahi hui: {e}\n👉 Assistant account member hai? Public link use karein.")
        return chat.id
    try:
        return int(link_or_id)
    except ValueError:
        raise ValueError("Invalid chat link ya ID.")

async def download_audio(message: Message) -> str:
    if not message.reply_to_message:
        raise ValueError("Kripya kisi audio file par reply karke `/play` command dein.")
    media = message.reply_to_message
    if not (media.audio or media.voice or media.video or media.document):
        raise ValueError("Reply kiya gaya message audio/video nahi hai.")
    await message.reply_text("⬇️ File download ho rahi hai...")
    path = await media.download(file_name=os.path.join(DOWNLOAD_DIR, ""))
    return path

def cleanup_file(chat_id: int):
    path = playing_files.pop(chat_id, None)
    if path and os.path.isfile(path) and DOWNLOAD_DIR in path:
        try:
            os.remove(path)
        except Exception:
            pass

# ---------- Commands ----------
@bot.on_message(filters.command("start") & filters.private)
async def start_handler(client: Client, message: Message):
    await message.reply_text(
        "👋 **VC Player Bot**\n\n"
        "**Commands:**\n"
        "• `/play <chat_link>` – audio file par reply karke\n"
        "• `/play <chat_link> <audio_url>` – direct URL se\n"
        "• `/stop <chat_link>` – audio band karke VC leave\n\n"
        "**Note:** Pehle group mein **Voice Chat start** karein aur **Assistant account** ko group mein add karein."
    )

@bot.on_message(filters.command("play") & filters.private)
async def play_handler(client: Client, message: Message):
    args = message.text.split(maxsplit=2)
    if len(args) < 2:
        await message.reply_text("**Usage:**\n`/play <chat_link>` (reply to audio)\n`/play <chat_link> <audio_url>`")
        return

    chat_link = args[1]
    audio_url = args[2] if len(args) == 3 else None

    try:
        chat_id = await resolve_chat_id(chat_link)
    except ValueError as e:
        await message.reply_text(f"❌ {e}")
        return

    if audio_url:
        audio_source = audio_url
    else:
        try:
            audio_source = await download_audio(message)
        except ValueError as e:
            await message.reply_text(f"❌ {e}")
            return
        except Exception as e:
            await message.reply_text(f"❌ Download error: {e}")
            return

    await message.reply_text("⏳ VC join kar raha hoon...")

    try:
        cleanup_file(chat_id)
        await call.play(chat_id, MediaStream(audio_source))
        playing_files[chat_id] = audio_source
        await message.reply_text("✅ Audio play ho raha hai!")
    except NoActiveGroupCall:
        await message.reply_text("❌ Group mein **active voice chat nahi** hai. Pehle VC start karein.")
    except Exception as e:
        await message.reply_text(f"❌ Error: {e}")

@bot.on_message(filters.command("stop") & filters.private)
async def stop_handler(client: Client, message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply_text("Usage: `/stop <chat_link>`")
        return
    try:
        chat_id = await resolve_chat_id(args[1])
        await call.leave_call(chat_id)
        cleanup_file(chat_id)
        await message.reply_text("⏹️ VC se leave kar diya.")
    except Exception as e:
        await message.reply_text(f"❌ Error: {e}")

@call.on_update(call_filters.stream_end())
async def stream_end_handler(client, update: Update):
    try:
        chat_id = update.chat_id
    except Exception:
        return
    cleanup_file(chat_id)
    try:
        await call.leave_call(chat_id)
    except Exception:
        pass

# ---------- Health Check ----------
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")
    def log_message(self, *args):
        pass

def run_health_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    logger.info(f"Health server running on port {port}")
    server.serve_forever()

# ---------- Main ----------
async def main():
    logger.info("Starting bot...")
    
    # 🔥 Render par webhook block na kare isliye pehle delete karein
    try:
        await bot.delete_webhook()
        logger.info("Webhook deleted successfully ✅")
    except Exception as e:
        logger.warning(f"Webhook delete error (Ignore if no webhook): {e}")

    await bot.start()
    logger.info("Bot started ✅")

    await user.start()
    logger.info("Assistant started ✅")

    await call.start()
    logger.info("PyTgCalls started ✅")

    me = await user.get_me()
    logger.info(f"Assistant account: {me.first_name} (@{me.username})")

    threading.Thread(target=run_health_server, daemon=True).start()
    await asyncio.Event().wait()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Stopping...")
