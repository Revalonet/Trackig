import os
import json
import time
import requests
import re
import sqlite3
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from dotenv import load_dotenv

# --- FUNGSI DARI SCRIPT ASLI ---
# Copy-paste semua fungsi dari script sebelumnya di sini.
# Pastikan semua fungsi seperti `get_instagram_user_data`, `format_profile_details`, dll. sudah ada.
# Untuk menjaga kode tetap rapi, saya tidak akan menuliskannya lagi di sini.
# Cukup tambahkan ke dalam file `main.py` Anda.

# --- FUNGSI DATABASE BARU ---

def init_db():
    """Menginisialisasi database SQLite untuk melacak pengguna."""
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            first_name TEXT,
            username TEXT,
            last_activity TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usage_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username_searched TEXT,
            timestamp TEXT
        )
    ''')
    conn.commit()
    conn.close()

def log_user_activity(user_id, first_name, username_tele):
    """Mencatat aktivitas pengguna ke database."""
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Update atau insert data pengguna
    cursor.execute('''
        INSERT OR REPLACE INTO users (user_id, first_name, username, last_activity)
        VALUES (?, ?, ?, ?)
    ''', (user_id, first_name, username_tele, timestamp))

    conn.commit()
    conn.close()

def log_search_query(user_id, username_searched):
    """Mencatat setiap pencarian yang dilakukan pengguna."""
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cursor.execute('''
        INSERT INTO usage_log (user_id, username_searched, timestamp)
        VALUES (?, ?, ?)
    ''', (user_id, username_searched, timestamp))
    conn.commit()
    conn.close()

def get_all_users():
    """Mengambil semua pengguna dari database."""
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, first_name, username, last_activity FROM users")
    users = cursor.fetchall()
    conn.close()
    return users

def get_total_searches():
    """Menghitung total pencarian yang sudah dilakukan."""
    conn = sqliteite3.connect('bot_data.db')
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM usage_log")
    total = cursor.fetchone()[0]
    conn.close()
    return total

# --- FUNGSI BOT TELEGRAM BARU ---

# Fungsi untuk perintah /start
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    log_user_activity(user.id, user.first_name, user.username)
    
    message = (
        "Halo! Saya adalah bot untuk mencari informasi profil Instagram.\n\n"
        "Gunakan perintah `/get <username>` untuk memulai. Contoh:\n"
        "`/get instagram`"
    )
    await update.message.reply_text(message)

# Fungsi untuk perintah /get
async def get_info_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    log_user_activity(user.id, user.first_name, user.username)

    if not context.args:
        await update.message.reply_text("Silakan berikan username. Contoh: `/get instagram`")
        return
    
    username = context.args[0].replace('@', '').strip()
    log_search_query(user.id, username)
    
    await update.message.reply_text(f"Sedang mencari data untuk *@{username}*...", parse_mode='Markdown')
    
    # (sisipkan kode pengambilan data dari skrip asli)

# Fungsi untuk perintah khusus admin
async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    admin_ids = os.getenv("ADMIN_IDS", "").split(',')
    
    if str(user.id) not in admin_ids:
        await update.message.reply_text("❌ Maaf, Anda tidak memiliki akses ke menu ini.")
        return

    users_list = get_all_users()
    total_searches = get_total_searches()

    user_count = len(users_list)
    
    user_info_text = "Daftar Pengguna:\n\n"
    for u in users_list:
        user_info_text += f"- ID: `{u[0]}`\n"
        user_info_text += f"  Nama: {u[1]} ({u[2]})\n"
        user_info_text += f"  Aktivitas Terakhir: {u[3]}\n\n"
    
    admin_message = (
        "*MENU ADMIN*\n\n"
        f"👥 *Total Pengguna:* {user_count}\n"
        f"🔎 *Total Pencarian:* {total_searches}\n\n"
        f"{user_info_text}"
    )
    await update.message.reply_text(admin_message, parse_mode='Markdown')

def main() -> None:
    init_db()  # Inisialisasi database saat bot dijalankan
    
    load_dotenv()
    TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    
    if not TOKEN:
        print("❌ Error: Variabel TELEGRAM_BOT_TOKEN tidak ditemukan. Pastikan file .env sudah diatur.")
        return

    application = Application.builder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("get", get_info_command))
    application.add_handler(CommandHandler("admin", admin_command))

    print("Bot sedang berjalan...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)
    
if __name__ == "__main__":
    main()
