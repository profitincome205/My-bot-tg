import telebot
import sqlite3
import logging
from telebot import types
from datetime import datetime

# --- লগিং সেটআপ (প্রফেশনাল ডিবাগিং এর জন্য) ---
logging.basicConfig(level=logging.INFO)

# --- কনফিগারেশন ---
TOKEN = '8672822103:AAFAaspLsxgtt4fEjcuYGG1rO3wBb0YMPs0'
ADMIN_ID = 8391960221 

bot = telebot.TeleBot(TOKEN, parse_mode="HTML")

# --- ডাটাবেস ক্লাস ---
class Database:
    def __init__(self, db_name='market_pro.db'):
        self.conn = sqlite3.connect(db_name, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        # ইউজার টেবিল
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS users 
            (user_id INTEGER PRIMARY KEY, username TEXT, balance REAL DEFAULT 0.0, joined_date TEXT)''')
        # প্রোডাক্ট টেবিল
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS products 
            (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, description TEXT, price REAL, photo_id TEXT)''')
        # ট্রানজেকশন টেবিল
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS transactions 
            (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, amount REAL, type TEXT, date TEXT)''')
        self.conn.commit()

    def register_user(self, user_id, username):
        self.cursor.execute("INSERT OR IGNORE INTO users (user_id, username, joined_date) VALUES (?, ?, ?)",
                            (user_id, username, datetime.now().strftime("%Y-%m-%d")))
        self.conn.commit()

    def get_balance(self, user_id):
        self.cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
        res = self.cursor.fetchone()
        return res[0] if res else 0.0

    def update_balance(self, user_id, amount):
        self.cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
        self.conn.commit()

db = Database()

# --- কিবোর্ড মেনু ফাংশনস ---
def main_keyboard(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("🛍 Shop Products"),
        types.KeyboardButton("👤 My Account"),
        types.KeyboardButton("💰 Deposit Balance"),
        types.KeyboardButton("📊 Statistics"),
        types.KeyboardButton("📞 Support")
    )
    if user_id == ADMIN_ID:
        markup.add(types.KeyboardButton("🔐 Admin Control"))
    return markup

# --- কমান্ড হ্যান্ডলার ---
@bot.message_handler(commands=['start'])
def welcome(message):
    user_id = message.from_user.id
    username = message.from_user.username or "No Username"
    db.register_user(user_id, username)
    
    welcome_text = (
        f"<b>👋 Welcome, {message.from_user.first_name}!</b>\n\n"
        f"আমাদের শপ বটটি এখন ১০০% অনলাইন। আপনি এখান থেকে ডিজিটাল পণ্য কিনতে পারেন।\n"
        f"————————————————\n"
        f"🆔 Your ID: <code>{user_id}</code>\n"
        f"💰 Balance: <b>{db.get_balance(user_id)} TK</b>"
    )
    bot.send_message(message.chat.id, welcome_text, reply_markup=main_keyboard(user_id))

# --- ইউজার প্যানেল লজিক ---
@bot.message_handler(func=lambda m: m.text == "👤 My Account")
def account_info(message):
    balance = db.get_balance(message.from_user.id)
    text = (
        "<b>👤 Account Dashboard</b>\n\n"
        f"🔹 Name: {message.from_user.first_name}\n"
        f"🔹 Balance: {balance} TK\n"
        f"🔹 Status: Active User\n"
    )
    bot.send_message(message.chat.id, text)

@bot.message_handler(func=lambda m: m.text == "💰 Deposit Balance")
def deposit_info(message):
    text = (
        "<b>💳 Add Funds to Wallet</b>\n\n"
        "১. বিকাশ পার্সোনাল: <code>01XXXXXXXXX</code>\n"
        "২. নগদ পার্সোনাল: <code>01XXXXXXXXX</code>\n\n"
        "টাকা পাঠানোর পর ট্রানজেকশন আইডি এবং আপনার ইউজার আইডি স্ক্রিনশটসহ অ্যাডমিনকে পাঠান।"
    )
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("📤 Submit Receipt", url="https://t.me/your_admin_username"))
    bot.send_message(message.chat.id, text, reply_markup=markup)

# --- অ্যাডমিন প্যানেল লজিক (Power Control) ---
@bot.message_handler(func=lambda m: m.text == "🔐 Admin Control" and m.from_user.id == ADMIN_ID)
def admin_panel(message):
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("➕ Add New Product", callback_data="adm_add_p"),
        types.InlineKeyboardButton("💸 Manage Balance", callback_data="adm_balance"),
        types.InlineKeyboardButton("📢 Broadcast Message", callback_data="adm_broadcast")
    )
    bot.send_message(message.chat.id, "<b>🛠 Professional Admin Dashboard</b>", reply_markup=markup)

# --- প্রোডাক্ট এডিং স্টেপস (অ্যাডমিন) ---
@bot.callback_query_handler(func=lambda call: call.data == "adm_add_p")
def start_add_product(call):
    msg = bot.send_message(call.message.chat.id, "📷 পন্যের ছবি (Photo) আপলোড করুন:")
    bot.register_next_step_handler(msg, process_p_photo)

def process_p_photo(message):
    if not message.photo:
        bot.send_message(message.chat.id, "❌ ছবি পাওয়া যায়নি। আবার চেষ্টা করুন।")
        return
    photo_id = message.photo[-1].file_id
    msg = bot.send_message(message.chat.id, "📝 পন্যের নাম এবং দাম দিন।\nফরম্যাট: <code>Name | Price</code>")
    bot.register_next_step_handler(msg, lambda m: save_product(m, photo_id))

def save_product(message, photo_id):
    try:
        name, price = message.text.split('|')
        db.cursor.execute("INSERT INTO products (name, price, photo_id) VALUES (?, ?, ?)", (name.strip(), float(price), photo_id))
        db.conn.commit()
        bot.send_message(message.chat.id, "✅ Product Successfully Added to Database!")
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {e}")

# --- ইউজার সাইড শপ ---
@bot.message_handler(func=lambda m: m.text == "🛍 Shop Products")
def show_shop(message):
    db.cursor.execute("SELECT * FROM products")
    prods = db.cursor.fetchall()
    if not prods:
        bot.send_message(message.chat.id, "📦 বর্তমানে কোন পন্য স্টকে নেই।")
        return
    
    for p in prods:
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton(f"🛒 Buy for {p[3]} TK", callback_data=f"buy_p_{p[0]}"))
        bot.send_photo(message.chat.id, p[4], caption=f"<b>🔥 {p[1]}</b>\n💰 Price: {p[3]} TK", reply_markup=markup)

# --- ব্যালেন্স এডিং (অ্যাডমিন) ---
@bot.callback_query_handler(func=lambda call: call.data == "adm_balance")
def start_bal_manage(call):
    msg = bot.send_message(call.message.chat.id, "ইউজার আইডি এবং এমাউন্ট দিন।\nফরম্যাট: <code>ID:Amount</code>")
    bot.register_next_step_handler(msg, process_bal_update)

def process_bal_update(message):
    try:
        uid, amt = message.text.split(':')
        db.update_balance(int(uid), float(amt))
        bot.send_message(message.chat.id, f"✅ User {uid} এর ব্যালেন্স {amt} TK আপডেট করা হয়েছে।")
        bot.send_message(int(uid), f"🎊 আপনার ওয়ালেটে <b>{amt} TK</b> যোগ করা হয়েছে!")
    except:
        bot.send_message(message.chat.id, "❌ ফরম্যাট ঠিক নেই।")

# --- রান বট ---
print("--- Bot Is Online ---")
bot.infinity_polling()
