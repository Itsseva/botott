import sqlite3
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Токен бота (получите у @BotFather)
BOT_TOKEN = "8006019137:AAHErSoliyoh_GXJzNaGgh1PXHLOh_npE64"
MANAGER_USERNAME = "@Operua_AI_manager"
ADMIN_IDS = [6171883917]  # Замените на ваш ID в Telegram

# Инициализация базы данных
def init_db():
    conn = sqlite3.connect('users.db', check_same_thread=False)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            balance REAL DEFAULT 100.0,
            start_date TEXT,
            last_update TEXT
        )
    ''')
    conn.commit()
    conn.close()

def get_or_create_user(user_id, username):
    conn = sqlite3.connect('users.db', check_same_thread=False)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()
    
    if user:
        last_update = datetime.fromisoformat(user[4])
        now = datetime.now()
        hours_passed = (now - last_update).total_seconds() / 3600
        
        if hours_passed >= 24:
            new_balance = user[2] * 1.02
            cursor.execute(
                'UPDATE users SET balance = ?, last_update = ? WHERE user_id = ?',
                (new_balance, now.isoformat(), user_id)
            )
            conn.commit()
            user = (user_id, username, new_balance, user[3], now.isoformat())
    else:
        now = datetime.now().isoformat()
        cursor.execute(
            'INSERT INTO users (user_id, username, balance, start_date, last_update) VALUES (?, ?, ?, ?, ?)',
            (user_id, username, 100.0, now, now)
        )
        conn.commit()
        user = (user_id, username, 100.0, now, now)
    
    conn.close()
    return user

# Функция для изменения баланса
def change_user_balance(user_id, new_balance):
    conn = sqlite3.connect('users.db', check_same_thread=False)
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    
    cursor.execute(
        'UPDATE users SET balance = ?, last_update = ? WHERE user_id = ?',
        (new_balance, now, user_id)
    )
    conn.commit()
    
    cursor.execute('SELECT username, balance FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        logger.info(f"Баланс пользователя {user[0]} изменен на: {user[1]:.2f}")
        return True
    else:
        logger.info("Пользователь не найден")
        return False

# Функция для получения всех пользователей
def get_all_users():
    conn = sqlite3.connect('users.db', check_same_thread=False)
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, username, balance FROM users')
    users = cursor.fetchall()
    conn.close()
    return users

def get_days_since_start(start_date_str):
    start_date = datetime.fromisoformat(start_date_str)
    now = datetime.now()
    return (now - start_date).days

def get_main_keyboard():
    keyboard = [
        [KeyboardButton("💰 Баланс"), KeyboardButton("👤 Профиль")],
        [KeyboardButton("💳 Пополнение"), KeyboardButton("📤 Вывод")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

# Команда /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    username = user.username or user.first_name
    
    get_or_create_user(user_id, username)
    
    # Проверяем админа
    if user_id in ADMIN_IDS:
        await update.message.reply_text(
            f"Привет, Админ {user.first_name}! 👑\n"
            "Доступные команды:\n"
            "/setbalance <user_id> <сумма> - изменить баланс\n"
            "/users - список всех пользователей\n\n"
            "Обычные функции:",
            reply_markup=get_main_keyboard()
        )
    else:
        await update.message.reply_text(
            f"Привет, {user.first_name}! 👋\n"
            "Добро пожаловать в наш бот!\n"
            "Выберите нужный раздел:",
            reply_markup=get_main_keyboard()
        )

# Команда /setbalance для админа
async def set_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("❌ У вас нет прав для этой команды")
        return
    
    if len(context.args) != 2:
        await update.message.reply_text(
            "⚠️ Использование: /setbalance <user_id> <баланс>\n"
            "Пример: /setbalance 123456789 500.50"
        )
        return
    
    try:
        target_user_id = int(context.args[0])
        new_balance = float(context.args[1])
        
        success = change_user_balance(target_user_id, new_balance)
        
        if success:
            await update.message.reply_text(
                f"✅ Баланс пользователя {target_user_id} изменен на {new_balance:.2f} $"
            )
        else:
            await update.message.reply_text("❌ Пользователь не найден")
            
    except ValueError:
        await update.message.reply_text("❌ Неверный формат. user_id должно быть числом, баланс - числом")

# Команда /users для просмотра всех пользователей
async def show_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("❌ У вас нет прав для этой команды")
        return
    
    users = get_all_users()
    
    if not users:
        await update.message.reply_text("📭 В базе нет пользователей")
        return
    
    message = "📊 Список всех пользователей:\n\n"
    for user in users:
        message += f"ID: {user[0]}\nИмя: {user[1]}\nБаланс: {user[2]:.2f} ₽\n{'-'*20}\n"
    
    await update.message.reply_text(message)

async def handle_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user = update.effective_user
    user_id = user.id
    username = user.username or user.first_name
    
    user_data = get_or_create_user(user_id, username)
    
    if text == "💰 Баланс":
        balance = user_data[2]
        await update.message.reply_text(
            f"💵 Ваш текущий баланс: {balance:.2f} $\n"
            "📈 Баланс увеличивается на 2% каждые 24 часа!"
        )
    
    elif text == "👤 Профиль":
        days_since_start = get_days_since_start(user_data[3])
        await update.message.reply_text(
            f"👤 Ваш профиль:\n"
            f"📛 Имя: {user.first_name}\n"
            f"🔹 Юзернейм: @{username if user.username else 'не указан'}\n"
            f"📅 Дней с регистрации: {days_since_start}\n"
            f"💰 Текущий баланс: {user_data[2]:.2f} $"
        )
    
    elif text == "💳 Пополнение":
        await update.message.reply_text(
            f"💳 Пополнение баланса\n\n"
            f"В настоящее время пополнение работает только через менеджера.\n"
            f"📞 Свяжитесь с нашим менеджером: {MANAGER_USERNAME}\n\n"
            f"Он поможет вам с пополнением счёта!"
        )
    
    elif text == "📤 Вывод":
        await update.message.reply_text(
            f"📤 Вывод средств\n\n"
            f"Для вывода средств необходимо обратиться к менеджеру.\n"
            f"📞 Напишите нашему менеджеру: {MANAGER_USERNAME}\n\n"
            f"Укажите сумму вывода и реквизиты для перевода."
        )

def main():
    init_db()
    application = Application.builder().token(BOT_TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("setbalance", set_balance))
    application.add_handler(CommandHandler("users", show_users))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_buttons))
    
    logger.info("Бот запущен!")
    logger.info("Админские команды: /setbalance, /users")
    
    application.run_polling()

if __name__ == "__main__":
    main()
