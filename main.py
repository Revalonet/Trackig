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

# --- FUNGSI DATABASE ---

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
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM usage_log")
    total = cursor.fetchone()[0]
    conn.close()
    return total

# --- FUNGSI PENGAMBIL DATA INSTAGRAM ---

def get_instagram_user_data(username):
    """Mengambil data profil Instagram dari username."""
    url = f"https://www.instagram.com/api/v1/users/web_profile_info/?username={username}"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'X-IG-App-ID': '936619743392459',
        'Accept': 'application/json',
        'Accept-Language': 'id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7',
    }
    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            return None
        else:
            return None
    except Exception as e:
        return None

def analyze_profile_completeness(user):
    completeness_score = 0
    total_items = 5
    if user.get('biography'): completeness_score += 1
    if user.get('external_url'): completeness_score += 1
    if user.get('profile_pic_url_hd'): completeness_score += 1
    if user.get('full_name') and user['full_name'].strip(): completeness_score += 1
    if user.get('edge_owner_to_timeline_media', {}).get('count', 0) > 0: completeness_score += 1
    percentage = (completeness_score / total_items) * 100
    return f"{percentage:.0f}%"

def get_account_age_estimate(user_data):
    try:
        posts = user_data['data']['user']['edge_owner_to_timeline_media']['edges']
        if posts:
            oldest_post = posts[-1]['node']['taken_at_timestamp']
            account_age = (datetime.now().timestamp() - oldest_post) / (365 * 24 * 3600)
            return f"{account_age:.1f} tahun"
    except:
        pass
    return "Tidak dapat diestimasi"

def analyze_following_pattern(followers, following):
    if following == 0: return "Tidak following siapapun"
    ratio = followers / following if following > 0 else 0
    if ratio > 10: return "Popular (Followers >> Following) 🎯"
    elif ratio > 5: return "Selective Following ⚡"
    elif ratio > 1: return "Balanced Following ⚖️"
    elif ratio > 0.5: return "Followback Strategy 🤝"
    else: return "Mass Following 📈"

def extract_profile_insights(user):
    bio = user.get('biography', '')
    insights = {
        'has_email': len(re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', bio)) > 0,
        'has_phone': len(re.findall(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}\b|\b\d{3}[-\s]?\d{4}[-\s]?\d{4}\b', bio)) > 0,
        'has_links': len(re.findall(r'https?://[^\s]+', bio)) > 0,
        'bio_length': len(bio),
        'word_count': len(bio.split())
    }
    return insights

def format_profile_details(data):
    if not data or 'data' not in data:
        return "❌ Data tidak valid."
    
    try:
        user = data['data']['user']
        followers = user['edge_followed_by']['count']
        following = user['edge_follow']['count']
        posts = user['edge_owner_to_timeline_media']['count']
        insights = extract_profile_insights(user)
        
        text = (
            f"*INFORMASI PENGGUNA*\n\n"
            f"👤 *Username:* @{user['username']}\n"
            f"✍️ *Nama Lengkap:* {user['full_name']}\n"
            f"📝 *Bio:* {user.get('biography', 'Tidak ada bio')}\n"
            f"🌐 *Website:* {user.get('external_url', 'Tidak ada')}\n"
            f"🔗 *Profil URL:* https://www.instagram.com/{user['username']}/\n\n"
            f"👥 *Followers:* {followers:,}\n"
            f"🤝 *Following:* {following:,}\n"
            f"🖼️ *Total Post:* {posts:,}\n"
            f"⚖️ *Rasio Follow:* {analyze_following_pattern(followers, following)}\n\n"
            f"✅ *Terverifikasi:* {'Ya' if user.get('is_verified') else 'Tidak'}\n"
            f"🔒 *Private:* {'Ya' if user.get('is_private') else 'Tidak'}\n"
            f"🏢 *Akun Bisnis:* {'Ya' if user.get('is_business_account') else 'Tidak'}\n"
            f"⏳ *Estimasi Usia Akun:* {get_account_age_estimate(data)}\n"
            f"📊 *Kelengkapan Profil:* {analyze_profile_completeness(user)}\n\n"
            f"🔍 *Analisis Bio:*\n"
            f"  - Panjang Bio: {insights['bio_length']} karakter\n"
            f"  - Jumlah Kata: {insights['word_count']} kata\n"
            f"  - Email di Bio: {'✅ Ya' if insights['has_email'] else '❌ Tidak'}\n"
            f"  - Telepon di Bio: {'✅ Ya' if insights['has_phone'] else '❌ Tidak'}\n"
            f"  - Link di Bio: {'✅ Ya' if insights['has_links'] else '❌ Tidak'}\n\n"
            f"ℹ️ *User ID:* {user.get('id', 'N/A')}"
        )
        return text
    except Exception as e:
        return f"❌ Terjadi kesalahan saat memproses data: {e}"

# --- FUNGSI BOT TELEGRAM ---

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    log_user_activity(user.id, user.first_name, user.username)
    
    message = (
        "Halo! Saya adalah bot untuk mencari informasi profil Instagram.\n\n"
        "Gunakan perintah `/get <username>` untuk memulai. Contoh:\n"
        "`/get instagram`"
    )
    await update.message.reply_text(message, parse_mode='Markdown')

async def get_info_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    log_user_activity(user.id, user.first_name, user.username)

    if not context.args:
        await update.message.reply_text("Silakan berikan username. Contoh: `/get instagram`")
        return
    
    username = context.args[0].replace('@', '').strip()
    log_search_query(user.id, username)
    
    message_sent = await update.message.reply_text(f"Sedang mencari data untuk *@{username}*...", parse_mode='Markdown')
    
    try:
        data = get_instagram_user_data(username)
        
        if data and 'data' in data:
            message = format_profile_details(data)
            await message_sent.edit_text(message, parse_mode='Markdown')
        else:
            await message_sent.edit_text(
                f"❌ Maaf, tidak dapat mengambil data untuk *@{username}*.\n\n"
                "Ini mungkin karena:\n"
                "• Username tidak ditemukan.\n"
                "• Akun bersifat private.\n"
                "• Instagram telah memblokir permintaan bot.\n"
                "• Struktur API Instagram telah berubah.",
                parse_mode='Markdown'
            )
            
    except Exception as e:
        print(f"Error saat memproses data: {e}")
        await message_sent.edit_text(
            f"❌ Terjadi kesalahan tak terduga saat mengambil data. Silakan coba lagi nanti.",
            parse_mode='Markdown'
        )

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
    if user_count > 0:
        for u in users_list:
            user_info_text += f"- ID: `{u[0]}`\n"
            user_info_text += f"  Nama: {u[1]} (@{u[2]})\n" if u[2] else f"  Nama: {u[1]}\n"
            user_info_text += f"  Aktivitas Terakhir: {u[3]}\n\n"
    else:
        user_info_text = "Belum ada pengguna terdaftar."
    
    admin_message = (
        "*MENU ADMIN*\n\n"
        f"👥 *Total Pengguna:* {user_count}\n"
        f"🔎 *Total Pencarian:* {total_searches}\n\n"
        f"{user_info_text}"
    )
    await update.message.reply_text(admin_message, parse_mode='Markdown')

# --- FUNGSI UTAMA ---

def main() -> None:
    init_db()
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
