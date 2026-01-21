import telebot
import time

# ================= CONFIG =================
TOKEN = "8422021895:AAHaOjarpQVp6-qjuDPzV7F_ERMjEMmajJo"
ADMIN_ID = 7422051598   # আপনার Telegram numeric ID

bot = telebot.TeleBot(TOKEN)

# ================= DATA =================
GAME_PRICES = {
    "carrom": {"3": 220, "10": 550, "30": 900},
    "soccer": {"3": 280, "10": 550, "30": 1100},
    "8bp": {"3": 480, "10": 1150, "30": 2600}
}

STOCK = {
    "carrom_3": 10, "carrom_10": 5, "carrom_30": 3,
    "soccer_3": 20, "soccer_10": 15, "soccer_30": 10,
    "8bp_3": 10, "8bp_10": 8, "8bp_30": 5
}

USERS = {}

# ================= HELPERS =================
def ensure_user(uid):
    if uid not in USERS:
        USERS[uid] = {
            "balance": 0,
            "plan": "",
            "game": "",
            "pending_payment": False
        }

# ================= KEYBOARDS =================
def main_menu():
    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("Purchase 3-Day", "Purchase 10-Day", "Purchase 30-Day")
    kb.row("Check Balance", "Check Stock")
    return kb

def game_menu():
    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("Carrom", "8BP", "Soccer")
    kb.row("Cancel")
    return kb

def confirm_menu():
    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("Confirm", "Cancel")
    return kb

# ================= START =================
@bot.message_handler(commands=["start"])
def start(msg):
    ensure_user(msg.from_user.id)
    bot.send_message(msg.chat.id, "👋 Welcome!\nSelect an option:", reply_markup=main_menu())

# ================= PURCHASE =================
@bot.message_handler(func=lambda m: m.text in ["Purchase 3-Day", "Purchase 10-Day", "Purchase 30-Day"])
def select_plan(msg):
    uid = msg.from_user.id
    ensure_user(uid)
    plan = msg.text.split("-")[0].split()[-1]
    USERS[uid]["plan"] = plan
    bot.send_message(msg.chat.id, "🎮 Select Game:", reply_markup=game_menu())

@bot.message_handler(func=lambda m: m.text in ["Carrom", "8BP", "Soccer"])
def select_game(msg):
    uid = msg.from_user.id
    ensure_user(uid)

    game = msg.text.lower()
    USERS[uid]["game"] = game

    plan = USERS[uid]["plan"]
    price = GAME_PRICES[game][plan]

    bot.send_message(
        msg.chat.id,
        f"✅ Confirm Purchase\n\n"
        f"Game: {game.upper()}\n"
        f"Plan: {plan} Day\n"
        f"Price: ₹{price}",
        reply_markup=confirm_menu()
    )

@bot.message_handler(func=lambda m: m.text == "Confirm")
def confirm_purchase(msg):
    uid = msg.from_user.id
    ensure_user(uid)

    game = USERS[uid]["game"]
    plan = USERS[uid]["plan"]
    price = GAME_PRICES[game][plan]
    stock_key = f"{game}_{plan}"

    if USERS[uid]["balance"] < price:
        kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
        kb.row("AddBalance", "Cancel")
        bot.send_message(
            msg.chat.id,
            f"❌ Your balance is low.\n\n"
            f"Required: ₹{price}\n"
            f"Your Balance: ₹{USERS[uid]['balance']}\n\n"
            f"👉 Click AddBalance",
            reply_markup=kb
        )
        return

    if STOCK.get(stock_key, 0) <= 0:
        bot.send_message(msg.chat.id, "❌ Out of stock.", reply_markup=main_menu())
        return

    USERS[uid]["balance"] -= price
    STOCK[stock_key] -= 1

    bot.send_message(
        msg.chat.id,
        f"🎉 Purchase Successful!\n\n"
        f"Game: {game.upper()}\n"
        f"Plan: {plan} Day\n"
        f"Remaining Balance: ₹{USERS[uid]['balance']}",
        reply_markup=main_menu()
    )

@bot.message_handler(func=lambda m: m.text == "Cancel")
def cancel(msg):
    bot.send_message(msg.chat.id, "❌ Cancelled.", reply_markup=main_menu())

# ================= ADD BALANCE =================
@bot.message_handler(func=lambda m: m.text == "AddBalance")
def add_balance(msg):
    uid = msg.from_user.id
    ensure_user(uid)
    USERS[uid]["pending_payment"] = True

    bot.send_message(msg.chat.id, "📸 Sending QR, please wait...")

    try:
        with open("qr.jpg", "rb") as photo:
            bot.send_photo(
                msg.chat.id,
                photo,
                caption=(
                    "Scan this QR and make payment.\n\n"
                    "✅ After payment send screenshot here.\n"
                    "💰 Balance will be added after admin verification.\n\n"
                    "📢 Transaction ID & amount must be visible.\n"
                    "Fake payment = BAN."
                )
            )
    except:
        bot.send_message(msg.chat.id, "❌ QR send failed. Try again.")

# ================= PAYMENT PROOF =================
@bot.message_handler(content_types=["photo"])
def payment_proof(msg):
    uid = msg.from_user.id
    ensure_user(uid)

    if not USERS[uid]["pending_payment"]:
        return

    USERS[uid]["pending_payment"] = False

    kb = telebot.types.InlineKeyboardMarkup()
    kb.add(
        telebot.types.InlineKeyboardButton("✅ Approve", callback_data=f"approve:{uid}"),
        telebot.types.InlineKeyboardButton("❌ Reject", callback_data=f"reject:{uid}")
    )

    bot.send_photo(
        ADMIN_ID,
        msg.photo[-1].file_id,
        caption=f"🧾 Payment proof received\nUser ID: {uid}",
        reply_markup=kb
    )

    bot.send_message(
        msg.chat.id,
        "⏳ Payment received.\nWaiting for admin verification."
    )

# ================= ADMIN ACTIONS =================
@bot.callback_query_handler(func=lambda call: call.data.startswith("approve"))
def approve_payment(call):
    if call.from_user.id != ADMIN_ID:
        return

    user_id = int(call.data.split(":")[1])
    ensure_user(user_id)

    game = USERS[user_id]["game"]
    plan = USERS[user_id]["plan"]

    amount = GAME_PRICES[game][plan] if game and plan else 0
    USERS[user_id]["balance"] += amount

    bot.send_message(
        user_id,
        f"✅ Payment verified!\n₹{amount} added to your balance."
    )
    bot.edit_message_caption(
        "✅ Payment Approved",
        call.message.chat.id,
        call.message.message_id
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith("reject"))
def reject_payment(call):
    if call.from_user.id != ADMIN_ID:
        return

    user_id = int(call.data.split(":")[1])

    bot.send_message(
        user_id,
        "❌ Payment rejected.\n\n"
        "If this is a mistake, contact admin:\n\n"
        "👉 Telegram: @gamingmitul_yt\n"
        "👉 WhatsApp: +91 69097 54662"
    )
    bot.edit_message_caption(
        "❌ Payment Rejected",
        call.message.chat.id,
        call.message.message_id
    )

# ================= CHECK =================
@bot.message_handler(func=lambda m: m.text == "Check Balance")
def check_balance(msg):
    ensure_user(msg.from_user.id)
    bot.send_message(msg.chat.id, f"💰 Your Balance: ₹{USERS[msg.from_user.id]['balance']}")

@bot.message_handler(func=lambda m: m.text == "Check Stock")
def check_stock(msg):
    text = (
        "📦 Current available stock:\n\n"
        "🎱 8BP:\n"
        f" - 3 day ➜ 🔑 {STOCK['8bp_3']} keys\n"
        f" - 10 day ➜ 🔑 {STOCK['8bp_10']} keys\n"
        f" - 30 day ➜ 🔑 {STOCK['8bp_30']} keys\n\n"
        "🎯 Carrom:\n"
        f" - 3 day ➜ 🔑 {STOCK['carrom_3']} keys\n"
        f" - 10 day ➜ 🔑 {STOCK['carrom_10']} keys\n"
        f" - 30 day ➜ 🔑 {STOCK['carrom_30']} keys\n\n"
        "⚽ Soccer:\n"
        f" - 3 day ➜ 🔑 {STOCK['soccer_3']} keys\n"
        f" - 10 day ➜ 🔑 {STOCK['soccer_10']} keys\n"
        f" - 30 day ➜ 🔑 {STOCK['soccer_30']} keys"
    )
    bot.send_message(msg.chat.id, text)

# ================= RUN =================
print("✅ Bot running...")
while True:
    try:
        bot.infinity_polling(skip_pending=True, timeout=60, long_polling_timeout=60)
    except Exception as e:
        print("Error:", e)
        time.sleep(5)
