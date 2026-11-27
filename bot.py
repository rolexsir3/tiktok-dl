import os
import re
import shutil
import tempfile
import asyncio
import yt_dlp
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes

# ================= CONFIGURATION =================
BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"      # Replace with your BotFather token
ADMIN_IDS = [123456789]                # Replace with your Telegram User ID (can add multiple like [123, 456])
# =================================================

def extract_tiktok_url(text):
    """Extracts a TikTok URL from the message text."""
    match = re.search(r'https?://[^\s]+tiktok\.com/[^\s]+', text)
    return match.group(0) if match else None

def download_tiktok_media(url):
    """Downloads the TikTok video or photos using yt-dlp."""
    temp_dir = tempfile.mkdtemp()
    
    # yt-dlp configuration for best quality
    ydl_opts = {
        'outtmpl': os.path.join(temp_dir, '%(id)s.%(ext)s'),
        'format': 'best',             # Downloads the highest quality available
        'quiet': True,                # Suppresses console output
        'no_warnings': True,
        'noprogress': True,
        'noplaylist': False,          # Required to download TikTok photo slideshows
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        # Get all downloaded files (videos or multiple images from slideshows)
        files = [os.path.join(temp_dir, f) for f in os.listdir(temp_dir) if os.path.isfile(os.path.join(temp_dir, f))]
        return files, temp_dir
    except Exception as e:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise e

async def handle_media_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles incoming messages and processes TikTok links."""
    user_id = update.effective_user.id
    text = update.message.text

    # 1. Check if the user is an admin
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Access Denied: You are not authorized to use this bot.")
        return

    # 2. Extract the URL
    url = extract_tiktok_url(text)
    if not url:
        await update.message.reply_text("❌ Please send a valid TikTok link.")
        return

    # 3. Notify user that downloading has started
    status_msg = await update.message.reply_text("⏳ Downloading in best quality... Please wait.")

    try:
        # Run the synchronous yt-dlp download in a background thread so it doesn't freeze the bot
        files, temp_dir = await asyncio.to_thread(download_tiktok_media, url)

        if not files:
            await status_msg.edit_text("❌ No media found at this link.")
            return

        # 4. Send the downloaded files back to the chat
        for file_path in files:
            file_ext = os.path.splitext(file_path)[1].lower()
            
            with open(file_path, 'rb') as media_file:
                if file_ext in ['.mp4', '.webm', '.mkv', '.mov']:
                    await update.message.reply_video(
                        video=media_file, 
                        supports_streaming=True,
                        caption="🎥 TikTok Video (Best Quality)"
                    )
                elif file_ext in ['.jpg', '.jpeg', '.png', '.webp']:
                    await update.message.reply_photo(
                        photo=media_file,
                        caption="🖼️ TikTok Photo"
                    )
                else:
                    # Fallback for any other file type
                    await update.message.reply_document(document=media_file)

        await status_msg.delete() # Delete the "Downloading..." message

    except Exception as e:
        error_text = str(e)
        # Provide a cleaner error message for common issues
        if "Private" in error_text or "login" in error_text.lower():
            await status_msg.edit_text("❌ Error: This video might be private or require a login.")
        else:
            await status_msg.edit_text(f"❌ Download failed: {error_text[:100]}...")
            
    finally:
        # 5. Clean up temporary files to prevent filling up your server's storage
        if 'temp_dir' in locals():
            shutil.rmtree(temp_dir, ignore_errors=True)

def main():
    """Start the bot."""
    print("Bot is starting...")
    app = Application.builder().token(BOT_TOKEN).build()

    # Listen for all text messages (links)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_media_request))

    # Start polling
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
