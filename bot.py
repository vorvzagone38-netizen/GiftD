"""
Telegram Mini-App Bot - Кейсы с подарками
Требуемые библиотеки:
pip install python-telegram-bot
"""

import logging
import sqlite3
import json
from datetime import datetime
from typing import Dict, List, Tuple, Optional
from enum import Enum
import random

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    ConversationHandler,
)

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


# Состояния для ConversationHandler (если понадобятся)
class States(Enum):
    MAIN_MENU = 0


# Конфигурация бота
BOT_TOKEN = "8414100608:AAGd_fiwaaCDlAc3W8CoNcgspPtqvnjm3I4"  # Замените на ваш токен
DATABASE_NAME = "cases_bot.db"

# Конфигурация кейсов и наград
CASES_CONFIG = {
    "basic": {
        "name": "⚡ Базовый кейс",
        "cost": 100,
        "rewards": [
            {"name": "🥉 Бронзовая монета", "chance": 0.5, "value": 10},
            {"name": "🥈 Серебряная монета", "chance": 0.3, "value": 50},
            {"name": "🥇 Золотая монета", "chance": 0.15, "value": 100},
            {"name": "💎 Алмаз", "chance": 0.05, "value": 500},
        ]
    },
    "premium": {
        "name": "🔥 Премиум кейс",
        "cost": 500,
        "rewards": [
            {"name": "🎮 Игровая консоль", "chance": 0.4, "value": 200},
            {"name": "💻 Ноутбук", "chance": 0.3, "value": 400},
            {"name": "🚗 Спорткар", "chance": 0.2, "value": 1000},
            {"name": "🏝️ Остров", "chance": 0.1, "value": 5000},
        ]
    }
}

# Процент реферального бонуса
REFERRAL_BONUS_PERCENT = 0.1  # 10% от потраченных звезд друга


# ===================== БАЗА ДАННЫХ =====================

def init_database():
    """Инициализация базы данных SQLite"""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()

    # Таблица пользователей
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        stars INTEGER DEFAULT 1000,
        referrer_id INTEGER,
        invited_count INTEGER DEFAULT 0,
        total_spent INTEGER DEFAULT 0,
        registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (referrer_id) REFERENCES users(user_id)
    )
    ''')

    # Таблица инвентаря
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        item_name TEXT,
        item_value INTEGER,
        obtained_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id)
    )
    ''')

    # Таблица истории операций
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action TEXT,
        details TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id)
    )
    ''')

    # Таблица реферальных начислений
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS referral_bonuses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        referrer_id INTEGER,
        referred_id INTEGER,
        amount INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (referrer_id) REFERENCES users(user_id),
        FOREIGN KEY (referred_id) REFERENCES users(user_id)
    )
    ''')

    conn.commit()
    conn.close()


def get_user_data(user_id: int) -> Dict:
    """Получение данных пользователя"""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()

    if user is None:
        # Создание нового пользователя
        cursor.execute('''
        INSERT INTO users (user_id, stars) 
        VALUES (?, 1000)
        ''', (user_id,))
        conn.commit()
        cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
        user = cursor.fetchone()

    conn.close()

    return {
        'user_id': user[0],
        'username': user[1],
        'stars': user[2],
        'referrer_id': user[3],
        'invited_count': user[4],
        'total_spent': user[5],
        'registered_at': user[6]
    }


def update_stars(user_id: int, amount: int):
    """Обновление количества звезд пользователя"""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET stars = stars + ? WHERE user_id = ?', (amount, user_id))
    conn.commit()
    conn.close()


def add_inventory_item(user_id: int, item_name: str, item_value: int):
    """Добавление предмета в инвентарь"""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO inventory (user_id, item_name, item_value) VALUES (?, ?, ?)',
        (user_id, item_name, item_value)
    )
    conn.commit()
    conn.close()


def get_inventory(user_id: int) -> List[Tuple]:
    """Получение инвентаря пользователя"""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'SELECT item_name, item_value, obtained_at FROM inventory WHERE user_id = ? ORDER BY obtained_at DESC',
        (user_id,)
    )
    items = cursor.fetchall()
    conn.close()
    return items


def add_history(user_id: int, action: str, details: str = ""):
    """Добавление записи в историю"""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO history (user_id, action, details) VALUES (?, ?, ?)',
        (user_id, action, details)
    )
    conn.commit()
    conn.close()


def get_history(user_id: int, limit: int = 10) -> List[Tuple]:
    """Получение истории пользователя"""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'SELECT action, details, created_at FROM history WHERE user_id = ? ORDER BY created_at DESC LIMIT ?',
        (user_id, limit)
    )
    history = cursor.fetchall()
    conn.close()
    return history


def add_referral_bonus(referrer_id: int, referred_id: int, amount: int):
    """Добавление реферального бонуса"""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO referral_bonuses (referrer_id, referred_id, amount) VALUES (?, ?, ?)',
        (referrer_id, referred_id, amount)
    )
    # Обновляем счетчик приглашенных
    cursor.execute('UPDATE users SET invited_count = invited_count + 1 WHERE user_id = ?', (referrer_id,))
    # Начисляем бонус рефереру
    cursor.execute('UPDATE users SET stars = stars + ? WHERE user_id = ?', (amount, referrer_id))
    conn.commit()
    conn.close()


def get_referral_stats(user_id: int) -> Dict:
    """Получение статистики по рефералам"""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()

    # Количество приглашенных
    cursor.execute('SELECT invited_count FROM users WHERE user_id = ?', (user_id,))
    invited_count = cursor.fetchone()[0]

    # Сумма бонусов
    cursor.execute('SELECT SUM(amount) FROM referral_bonuses WHERE referrer_id = ?', (user_id,))
    total_bonus = cursor.fetchone()[0] or 0

    conn.close()

    return {
        'invited_count': invited_count,
        'total_bonus': total_bonus
    }


# ===================== ГЕНЕРАЦИЯ КЛАВИАТУР =====================

def get_main_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура главного меню"""
    keyboard = [
        [InlineKeyboardButton("👤 Профиль", callback_data="profile")],
        [InlineKeyboardButton("🎁 Кейсы", callback_data="cases_menu")],
        [InlineKeyboardButton("🎰 Розыгрыши", callback_data="raffles")],
        [InlineKeyboardButton("👥 Друзья", callback_data="friends")],
        [InlineKeyboardButton("❓ Помощь", callback_data="help")]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_cases_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора кейсов"""
    keyboard = []
    for case_id, case in CASES_CONFIG.items():
        keyboard.append([
            InlineKeyboardButton(
                f"{case['name']} - {case['cost']} ⭐",
                callback_data=f"open_case_{case_id}"
            )
        ])
    keyboard.append([
        InlineKeyboardButton("🔄 Демо-прокрутка", callback_data="demo_spin"),
        InlineKeyboardButton("🔙 Назад", callback_data="main_menu")
    ])
    return InlineKeyboardMarkup(keyboard)


def get_back_to_menu_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура с кнопкой 'Назад'"""
    keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]]
    return InlineKeyboardMarkup(keyboard)


def get_back_to_cases_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура с кнопкой 'Назад к кейсам'"""
    keyboard = [[InlineKeyboardButton("🔙 К кейсам", callback_data="cases_menu")]]
    return InlineKeyboardMarkup(keyboard)


# ===================== ФУНКЦИИ БИЗНЕС-ЛОГИКИ =====================

def open_case(user_id: int, case_id: str, is_demo: bool = False) -> Optional[Dict]:
    """
    Открытие кейса
    Возвращает информацию о выигрыше или None если недостаточно звезд
    """
    case = CASES_CONFIG.get(case_id)
    if not case:
        return None

    user_data = get_user_data(user_id)

    # Проверка баланса (кроме демо-режима)
    if not is_demo and user_data['stars'] < case['cost']:
        return None

    # Генерация награды на основе вероятностей
    reward = generate_reward(case['rewards'])

    if not is_demo:
        # Списание звезд
        update_stars(user_id, -case['cost'])

        # Добавление в инвентарь
        add_inventory_item(user_id, reward['name'], reward['value'])

        # Запись в историю
        details = f"Кейс: {case['name']}, Предмет: {reward['name']}, Стоимость: {case['cost']}"
        add_history(user_id, "CASE_OPENED", details)

        # Обновление общей потраченной суммы (для реферальной системы)
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute('UPDATE users SET total_spent = total_spent + ? WHERE user_id = ?',
                       (case['cost'], user_id))
        conn.commit()
        conn.close()

        # Проверка реферального бонуса
        if user_data['referrer_id']:
            bonus = int(case['cost'] * REFERRAL_BONUS_PERCENT)
            add_referral_bonus(user_data['referrer_id'], user_id, bonus)

    return {
        'case_name': case['name'],
        'case_cost': case['cost'] if not is_demo else 0,
        'reward': reward,
        'is_demo': is_demo
    }


def generate_reward(rewards_config: List[Dict]) -> Dict:
    """Генерация награды на основе вероятностей"""
    r = random.random()
    cumulative_probability = 0

    for reward in rewards_config:
        cumulative_probability += reward['chance']
        if r <= cumulative_probability:
            return reward.copy()

    # На всякий случай возвращаем последнюю награду
    return rewards_config[-1].copy()


# ===================== ОБРАБОТЧИКИ КОМАНД =====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user = update.effective_user
    user_id = user.id

    # Проверка реферальной ссылки
    args = context.args
    referrer_id = None
    if args and args[0].isdigit():
        referrer_id = int(args[0])
        # Проверяем, что реферер существует и это не сам пользователь
        if referrer_id != user_id:
            conn = sqlite3.connect(DATABASE_NAME)
            cursor = conn.cursor()
            cursor.execute('SELECT user_id FROM users WHERE user_id = ?', (referrer_id,))
            if cursor.fetchone():
                # Обновляем реферера у пользователя
                cursor.execute('UPDATE users SET referrer_id = ? WHERE user_id = ?',
                               (referrer_id, user_id))
                conn.commit()
            conn.close()

    # Получаем или создаем пользователя
    user_data = get_user_data(user_id)

    welcome_text = (
        f"👋 Привет, {user.first_name}!\n\n"
        "🎮 Добро пожаловать в мир кейсов и подарков!\n\n"
        "✨ У вас есть 1000 звезд для старта!\n"
        "🎁 Открывайте кейсы и получайте ценные подарки\n"
        "👥 Приглашайте друзей и получайте бонусы\n\n"
        "Выберите раздел в меню ниже:"
    )

    # Добавляем приветственный бонус за реферала
    if referrer_id and referrer_id != user_id:
        welcome_text += f"\n\n✅ Вы зарегистрированы по приглашению друга!"

    await update.message.reply_text(
        welcome_text,
        reply_markup=get_main_keyboard()
    )

    return States.MAIN_MENU


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = (
        "📚 *Помощь по боту*\n\n"
        "🎁 *Кейсы* - открывайте кейсы за звезды и получайте подарки\n"
        "🔄 *Демо-прокрутка* - тестируйте кейсы бесплатно\n"
        "👤 *Профиль* - ваш баланс, инвентарь и история\n"
        "🎰 *Розыгрыши* - участвуйте в лотереях\n"
        "👥 *Друзья* - приглашайте друзей и получайте бонусы\n\n"
        "💰 *Звезды* - внутренняя валюта бота\n"
        "🎁 *Подарки* - хранятся в вашем инвентаре\n\n"
        "📱 Используйте кнопки для навигации"
    )

    await update.message.reply_text(
        help_text,
        parse_mode='Markdown',
        reply_markup=get_main_keyboard()
    )


# ===================== ОБРАБОТЧИКИ CALLBACK-ЗАПРОСОВ =====================

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Основной обработчик callback-запросов"""
    query = update.callback_query
    await query.answer()

    callback_data = query.data
    user_id = query.from_user.id

    if callback_data == "main_menu":
        await show_main_menu(query)

    elif callback_data == "profile":
        await show_profile(query, user_id)

    elif callback_data == "cases_menu":
        await show_cases_menu(query)

    elif callback_data == "raffles":
        await show_raffles(query, user_id)

    elif callback_data == "friends":
        await show_friends(query, user_id)

    elif callback_data == "help":
        await show_help(query)

    elif callback_data.startswith("open_case_"):
        case_id = callback_data.replace("open_case_", "")
        await open_case_handler(query, user_id, case_id, is_demo=False)

    elif callback_data == "demo_spin":
        await demo_spin_handler(query, user_id)

    elif callback_data == "inventory":
        await show_inventory(query, user_id)

    elif callback_data == "history":
        await show_history(query, user_id)

    elif callback_data == "referral_link":
        await show_referral_link(query, user_id)


async def show_main_menu(query):
    """Показ главного меню"""
    await query.edit_message_text(
        text="📱 *Главное меню*\n\nВыберите раздел:",
        parse_mode='Markdown',
        reply_markup=get_main_keyboard()
    )


async def show_profile(query, user_id):
    """Показ профиля пользователя"""
    user_data = get_user_data(user_id)

    profile_text = (
        f"👤 *Профиль пользователя*\n\n"
        f"🆔 ID: `{user_id}`\n"
        f"⭐ Звезды: *{user_data['stars']}*\n"
        f"💰 Всего потрачено: *{user_data['total_spent']}*\n"
        f"👥 Приглашено друзей: *{user_data['invited_count']}*\n"
        f"📅 Регистрация: {user_data['registered_at'][:10]}\n"
    )

    keyboard = [
        [InlineKeyboardButton("🎒 Инвентарь", callback_data="inventory")],
        [InlineKeyboardButton("📜 История", callback_data="history")],
        [InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]
    ]

    await query.edit_message_text(
        text=profile_text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def show_cases_menu(query):
    """Показ меню кейсов"""
    cases_text = "🎁 *Доступные кейсы*\n\n"

    for case_id, case in CASES_CONFIG.items():
        cases_text += f"{case['name']}\n"
        cases_text += f"Стоимость: *{case['cost']}* ⭐\n"
        cases_text += "Награды: "
        rewards = ", ".join([r['name'] for r in case['rewards']])
        cases_text += f"{rewards}\n\n"

    cases_text += "Выберите кейс для открытия:"

    await query.edit_message_text(
        text=cases_text,
        parse_mode='Markdown',
        reply_markup=get_cases_keyboard()
    )


async def open_case_handler(query, user_id, case_id, is_demo=False):
    """Обработчик открытия кейса"""
    result = open_case(user_id, case_id, is_demo)

    if result is None:
        await query.answer("❌ Недостаточно звезд!", show_alert=True)
        return

    if is_demo:
        result_text = (
            f"🔄 *Демо-прокрутка*\n\n"
            f"🎁 Кейс: {result['case_name']}\n"
            f"🎉 Вы выиграли: *{result['reward']['name']}*\n"
            f"💰 Стоимость предмета: {result['reward']['value']} ⭐\n\n"
            f"💡 Это демо-режим, предмет не добавлен в инвентарь"
        )
    else:
        result_text = (
            f"🎉 *Поздравляем!*\n\n"
            f"🎁 Кейс: {result['case_name']}\n"
            f"💸 Стоимость: {result['case_cost']} ⭐\n"
            f"🎁 Вы выиграли: *{result['reward']['name']}*\n"
            f"💰 Стоимость предмета: {result['reward']['value']} ⭐\n\n"
            f"✅ Предмет добавлен в ваш инвентарь!"
        )

    await query.edit_message_text(
        text=result_text,
        parse_mode='Markdown',
        reply_markup=get_back_to_cases_keyboard()
    )


async def demo_spin_handler(query, user_id):
    """Обработчик демо-прокрутки"""
    # Выбираем случайный кейс для демо-режима
    case_id = random.choice(list(CASES_CONFIG.keys()))
    await open_case_handler(query, user_id, case_id, is_demo=True)


async def show_inventory(query, user_id):
    """Показ инвентаря"""
    items = get_inventory(user_id)

    if not items:
        inventory_text = "🎒 *Ваш инвентарь пуст*\n\nОткройте кейсы, чтобы получить подарки!"
    else:
        inventory_text = "🎒 *Ваш инвентарь*\n\n"
        total_value = 0

        for i, (name, value, date) in enumerate(items[:20], 1):  # Ограничиваем 20 предметами
            inventory_text += f"{i}. {name}\n"
            inventory_text += f"   💰 Стоимость: {value} ⭐\n"
            inventory_text += f"   📅 Получен: {date[:10]}\n\n"
            total_value += value

        inventory_text += f"📊 *Всего предметов:* {len(items)}\n"
        inventory_text += f"💰 *Общая стоимость:* {total_value} ⭐"

    keyboard = [[InlineKeyboardButton("🔙 В профиль", callback_data="profile")]]

    await query.edit_message_text(
        text=inventory_text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def show_history(query, user_id):
    """Показ истории операций"""
    history_items = get_history(user_id, limit=15)

    if not history_items:
        history_text = "📜 *История операций пуста*\n\nЗдесь будут отображаться ваши действия"
    else:
        history_text = "📜 *Последние операции*\n\n"

        for i, (action, details, date) in enumerate(history_items, 1):
            time_str = date[11:16] if len(date) > 10 else date
            history_text += f"• *{action.replace('_', ' ').title()}*\n"
            if details:
                history_text += f"  {details}\n"
            history_text += f"  ⏰ {date[:10]} {time_str}\n\n"

    keyboard = [[InlineKeyboardButton("🔙 В профиль", callback_data="profile")]]

    await query.edit_message_text(
        text=history_text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def show_raffles(query, user_id):
    """Показ розыгрышей"""
    user_data = get_user_data(user_id)

    raffle_text = (
        "🎰 *Розыгрыши и лотереи*\n\n"
        "💰 *Супер-лотерея*\n"
        "Призовой фонд: *10,000 ⭐*\n"
        "Билет: 50 ⭐\n"
        "Розыгрыш: ежедневно в 20:00\n\n"
        "🎁 *Еженедельный розыгрыш*\n"
        "Главный приз: Премиум кейс ×5\n"
        "Участие: бесплатно\n"
        "Требование: открыть 10 кейсов за неделю\n\n"
        "*Ваш баланс:* {stars} ⭐"
    ).format(stars=user_data['stars'])

    keyboard = [
        [InlineKeyboardButton("🎫 Купить лотерейный билет (50 ⭐)", callback_data="buy_lottery")],
        [InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]
    ]

    await query.edit_message_text(
        text=raffle_text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def show_friends(query, user_id):
    """Показ раздела друзей"""
    stats = get_referral_stats(user_id)
    user_data = get_user_data(user_id)

    friends_text = (
        "👥 *Реферальная система*\n\n"
        "📊 *Ваша статистика:*\n"
        f"👥 Приглашено друзей: *{stats['invited_count']}*\n"
        f"💰 Получено бонусов: *{stats['total_bonus']} ⭐*\n\n"
        "🎁 *Условия программы:*\n"
        "• За каждого приглашенного друга вы получаете *10%* от потраченных им звезд\n"
        "• Ваш друг также получает *100 ⭐* бонуса при регистрации\n"
        "• Максимальный бонус: *10,000 ⭐* с одного друга\n\n"
        f"*Ваша реферальная ссылка:*\n"
        f"`https://t.me/your_bot_username?start={user_id}`\n\n"
        "Отправьте эту ссылку друзьям!"
    )

    keyboard = [
        [InlineKeyboardButton("📋 Копировать ссылку", callback_data="referral_link")],
        [InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]
    ]

    await query.edit_message_text(
        text=friends_text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def show_referral_link(query, user_id):
    """Показ реферальной ссылки"""
    link = f"https://t.me/your_bot_username?start={user_id}"

    await query.answer(
        f"Ссылка скопирована! Отправьте ее друзьям:\n{link}",
        show_alert=True
    )


async def show_help(query):
    """Показ помощи"""
    help_text = (
        "📚 *Помощь по боту*\n\n"
        "*Основные функции:*\n"
        "🎁 *Кейсы* - открывайте кейсы за звезды\n"
        "🔄 *Демо-режим* - тестируйте кейсы бесплатно\n"
        "👤 *Профиль* - баланс и инвентарь\n"
        "🎰 *Розыгрыши* - лотереи и конкурсы\n"
        "👥 *Друзья* - приглашайте и получайте бонусы\n\n"
        "*Команды:*\n"
        "/start - Начать работу с ботом\n"
        "/help - Показать это сообщение\n\n"
        "💡 *Совет:* Регулярно проверяйте розыгрыши!"
    )

    await query.edit_message_text(
        text=help_text,
        parse_mode='Markdown',
        reply_markup=get_back_to_menu_keyboard()
    )


# ===================== ГЛАВНАЯ ФУНКЦИЯ =====================

def main():
    """Основная функция запуска бота"""
    # Инициализация базы данных
    init_database()

    # Создание приложения
    application = Application.builder().token(BOT_TOKEN).build()

    # Добавление обработчиков команд
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))

    # Добавление обработчика callback-запросов
    application.add_handler(CallbackQueryHandler(handle_callback))

    # Запуск бота
    print("Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()