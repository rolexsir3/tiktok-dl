import os
import re
import shutil
import tempfile
import asyncio
import yt_dlp
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# ================= CONFIGURATION =================
BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"      # Replace with your BotFather token
ADMIN_IDS = [123456789]                # Replace with your Telegram User ID
BOT_NAME = "tiktok-dl"
# =================================================

def extract_tiktok_url(text):
    """Extracts a TikTok URL from the message text."""
    match = re.search(r'https?://[^\s]+tiktok\.com/[^\s]+', text)
    return match.group(0) if match else None

def download_tiktok_media(url):
    """Downloads the TikTok video or photos using yt-dlp."""
    temp_dir = tempfile.mkdtemp()
    
    ydl_opts = {
        'outtmpl': os.path.join(temp_dir, '%(id)s.%(ext)s'),
        'format': 'best',             
        'quiet': True,                
        'no_warnings': True,
        'noprogress': True,
        'noplaylist': False,          
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        files = [os.path.join(temp_dir, f) for f in os.listdir(temp_dir) if os.path.isfile(os.path.join(temp_dir, f))]
        return files, temp_dir
    except Exception as e:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise e

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles the /start command."""
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text(f"⛔ Access Denied. {BOT_NAME} is for authorized users only.")
        return

    await update.message.reply_text(
        f"👋 Welcome to *{BOT_NAME}*!\n\n"
        f"I am your private downloader for TikTok videos and photo slideshows in the best quality (no watermarks).\n\n"
        f"Just send me a TikTok link to get started! 🚀",
        parse_mode='Markdown'
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles the /help command."""
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text(f"⛔ Access Denied.")
        return

    await update.message.reply_text(
        f"📖 *{BOT_NAME} Help:*\n\n"
        f"1️⃣ Copy a TikTok video or photo link.\n"
        f"2️⃣ Send it to me here.\n"
        f"3️⃣ I will download and send it back in the highest quality!\n\n"
        f"⚠️ *Note:* Telegram has a 50MB file limit. Extremely long videos might fail.",
        parse_mode='Markdown'
    )

async def handle_media_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles incoming messages and processes TikTok links."""
    user_id = update.effective_user.id
    text = update.message.text

    if user_id not in ADMIN_IDS:
        await update.message.reply_text(f"⛔ Access Denied: You are not authorized to use {BOT_NAME}.")
        return

    url = extract_tiktok_url(text)
    if not url:
        await update.message.reply_text("❌ Please send a valid TikTok link.")
        return

    status_msg = await update.message.reply_text(f"⏳ {BOT_NAME} is downloading in best quality... Please wait.")

    try:
        files, temp_dir = await asyncio.to_thread(download_tiktok_media, url)

        if not files:
            await status_msg.edit_text("❌ No media found at this link.")
            return

        for file_path in files:
            file_ext = os.path.splitext(file_path)[1].lower()
            
            with open(file_path, 'rb') as media_file:
                if file_ext in ['.mp4', '.webm', '.mkv', '.mov']:
                    await update.message.reply_video(
                        video=media_file, 
                        supports_streaming=True,
                        caption=f"🎥 Downloaded by {BOT_NAME} (Best Quality)"
                    )
                elif file_ext in ['.jpg', '.jpeg', '.png', '.webp']:
                    await update.message.reply_photo(
                        photo=media_file,
                        caption=f"🖼️ Downloaded by {BOT_NAME}"
                    )
                else:
                    await update.message.reply_document(document=media_file)

        await status_msg.delete() 

    except Exception as e:
        error_text = str(e)
        if "Private" in error_text or "login" in error_text.lower():
            await status_msg.edit_text("❌ Error: This video might be private or require a login.")
        else:
            await status_msg.edit_text(f"❌ {BOT_NAME} download failed: {error_text[:100]}...")
            
    finally:
        if 'temp_dir' in locals():
            shutil.rmtree(temp_dir, ignore_errors=True)

def main():
    """Start the bot."""
    print(f"Starting {BOT_NAME}...")
    app = Application.builder().token(BOT_TOKEN).build()

    # Register command handlers
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))

    # Register message handler for links
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_media_request))

    print(f"{BOT_NAME} is running. Press Ctrl+C to stop.")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
