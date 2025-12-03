import sqlite3
import sys
import time
import threading
from datetime import datetime
import telebot
from telebot import types

# ================= КОНФИГУРАЦИЯ =================
API_TOKEN = '8503578636:AAGoms19QfSNE1vpzEJXTS0OBEobTNT1QTQ'
ADMIN_ID = 6270213083

# Инициализация бота (без Async)
bot = telebot.TeleBot(API_TOKEN)
DB_FILE = 'bot_database.db'

# ================= СОСТОЯНИЯ (В ПАМЯТИ) =================
user_states = {}
user_data = {}

# Константы состояний
STATE_NONE = 0
STATE_REG_TIME = 1
STATE_REG_DATE = 2
STATE_REG_PHONE = 3
STATE_REG_EMAIL = 4

STATE_ADMIN_EDITING = 100
STATE_ADMIN_MESSAGING = 101

# ================= РАБОТА С БАЗОЙ ДАННЫХ =================

def get_db_connection():
    # check_same_thread=False обязателен для telebot
    return sqlite3.connect(DB_FILE, check_same_thread=False, timeout=10)

def init_db():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Таблицы
        cursor.execute('''CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, 
            join_date TEXT, has_enrolled INTEGER DEFAULT 0
        )''')
        
        cursor.execute('''CREATE TABLE IF NOT EXISTS bot_texts (
            key_name TEXT PRIMARY KEY, text_value TEXT
        )''')

        # --- ТЕКСТЫ ПО УМОЛЧАНИЮ ---
        webinar_desc = """🇺🇸 <b>Финансы в США: Как не потерять, а заработать?</b>

Живёте в США? Разберитесь в налогах и инвестициях на бесплатном вебинаре!

<b>На встрече обсудим:</b>
• Как работает фин. система, налоги и пенсии
• Кредиты vs Инвестиции: с чего начать?
• Можно ли начать инвестировать с $500?

👨‍🏫 <b>Спикер:</b> Лицензированный фин. консультант.
⏱ <b>Время:</b> 40 мин + вопросы."""

        defaults = {
            # --- Главное меню ---
            'msg_welcome': '👋 Добро пожаловать! Выберите интересующий вас раздел:',
            'btn_main_webinar': 'Записаться на онлайн вебинар 🎓',
            'btn_main_consult': 'Получить консультацию 👨‍🏫',
            'btn_main_support': 'Support / Поддержка 🆘',
            'link_contact': 'https://t.me/stefan_dubrovsky',
            
            # --- Сценарий вебинара ---
            'msg_webinar_desc': webinar_desc,
            'msg_pre_reg': '☝️ <i>Это дополнительная информация. Нажмите кнопку внизу, чтобы перейти к записи.</i>',
            'msg_reg_start': '👇 Нажмите на кнопку <b>"ЗАПИСАТЬСЯ"</b> внизу экрана, чтобы начать:',
            
            # --- Кнопки действий ---
            'btn_reply_register': 'ЗАПИСАТЬСЯ ✅',
            'btn_cancel': '❌ Отмена',
            
            # --- Анкета ---
            'q_time': '1️⃣ Укажите желаемое <b>ВРЕМЯ</b> (например: 19:00):',
            'q_date': '2️⃣ Укажите <b>ДАТУ</b> (например: 25.11):',
            'q_phone': '3️⃣ Ваш номер <b>ТЕЛЕФОНА</b>:',
            'q_email': '4️⃣ Ваша <b>ПОЧТА</b> (Email):',
            'msg_success': '✅ <b>Вы успешно записаны!</b> Мы свяжемся с вами в ближайшее время.',
            'msg_cancel': 'Действие отменено.'
        }

        for k, v in defaults.items():
            cursor.execute('INSERT OR IGNORE INTO bot_texts (key_name, text_value) VALUES (?, ?)', (k, v))
        
        conn.commit()
        conn.close()
        print("✅ База данных подключена.")
    except Exception as e:
        print(f"❌ Ошибка БД: {e}")

def get_text(key):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute('SELECT text_value FROM bot_texts WHERE key_name=?', (key,))
        res = cur.fetchone()
        conn.close()
        return res[0] if res else f"❌ {key}"
    except Exception as e:
        print(f"Ошибка чтения {key}: {e}")
        return "Error"

def set_text(key, val):
    try:
        conn = get_db_connection()
        conn.execute('UPDATE bot_texts SET text_value=? WHERE key_name=?', (val, key))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Ошибка записи: {e}")

def update_user(uid, uname, fname):
    try:
        conn = get_db_connection()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute('INSERT OR IGNORE INTO users (user_id, username, first_name, join_date) VALUES (?, ?, ?, ?)',
                     (uid, uname, fname, now))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Ошибка юзера: {e}")

def mark_enrolled(uid):
    try:
        conn = get_db_connection()
        conn.execute('UPDATE users SET has_enrolled=1 WHERE user_id=?', (uid,))
        conn.commit()
        conn.close()
    except:
        pass

# ================= КЛАВИАТУРЫ =================

def kb_main():
    markup = types.InlineKeyboardMarkup(row_width=1)
    btn1 = types.InlineKeyboardButton(get_text('btn_main_webinar'), callback_data='act_webinar')
    
    link = get_text('link_contact')
    if not link.startswith('http'): link = 'https://t.me/' 
    
    btn2 = types.InlineKeyboardButton(get_text('btn_main_consult'), url=link)
    btn3 = types.InlineKeyboardButton(get_text('btn_main_support'), url=link)
    markup.add(btn1, btn2, btn3)
    return markup

def kb_register():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.row(get_text('btn_reply_register'))
    markup.row(get_text('btn_cancel'))
    return markup

def kb_admin():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("📊 Статистика", "✏️ Редактор")
    markup.row("👥 Рассылка", "🔙 Выход")
    return markup

# ================= ХЕНДЛЕРЫ =================

@bot.message_handler(commands=['start'])
def start_handler(message):
    try:
        print(f"Start command from {message.from_user.id}") # Лог в консоль
        update_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
        user_states[message.chat.id] = STATE_NONE
        
        bot.send_message(
            message.chat.id, 
            get_text('msg_welcome'), 
            reply_markup=kb_main(),
            parse_mode='HTML'
        )
    except Exception as e:
        print(f"Ошибка start: {e}")

@bot.message_handler(commands=['admin'])
def admin_handler(message):
    if message.from_user.id == ADMIN_ID:
        user_states[message.chat.id] = STATE_NONE
        bot.send_message(message.chat.id, "👨‍💻 Админ-панель:", reply_markup=kb_admin())

# --- ОБРАБОТКА ИНЛАЙН КНОПОК ---
@bot.callback_query_handler(func=lambda call: True)
def callback_listener(call):
    try:
        bot.answer_callback_query(call.id)
    except: pass

    uid = call.from_user.id
    
    try:
        # ПОЛЬЗОВАТЕЛЬ: Нажал на вебинар
        if call.data == 'act_webinar':
            user_states[uid] = STATE_NONE
            
            # 1. Описание
            desc = get_text('msg_webinar_desc')
            bot.send_message(uid, desc, parse_mode='HTML')
            time.sleep(0.5) # Небольшая пауза для естественности
            
            # 2. Доп текст
            pre_reg = get_text('msg_pre_reg')
            if pre_reg and len(pre_reg) > 2:
                bot.send_message(uid, pre_reg, parse_mode='HTML')
                time.sleep(0.5)

            # 3. Призыв и кнопка
            msg_start = get_text('msg_reg_start')
            bot.send_message(uid, msg_start, parse_mode='HTML', reply_markup=kb_register())

        # АДМИН: Категории редактора
        elif uid == ADMIN_ID and call.data.startswith('cat_'):
            cat = call.data
            kb = types.InlineKeyboardMarkup(row_width=1)
            
            if cat == 'cat_main':
                items = {
                    'msg_welcome': 'Текст: Приветствие (/start)',
                    'btn_main_webinar': 'Кнопка: Вебинар',
                    'btn_main_consult': 'Кнопка: Консультация',
                    'btn_main_support': 'Кнопка: Support',
                    'link_contact': 'Ссылка контакта'
                }
            elif cat == 'cat_webinar':
                items = {
                    'msg_webinar_desc': 'Текст: Описание вебинара',
                    'msg_pre_reg': 'Текст: Доп. инфо (2-е сообщение)',
                    'msg_reg_start': 'Текст: Призыв (перед кнопкой)',
                    'btn_reply_register': 'Кнопка: ЗАПИСАТЬСЯ',
                    'btn_cancel': 'Кнопка: ОТМЕНА'
                }
            elif cat == 'cat_form':
                items = {
                    'q_time': 'Вопрос: Время',
                    'q_date': 'Вопрос: Дата',
                    'q_phone': 'Вопрос: Телефон',
                    'q_email': 'Вопрос: Email',
                    'msg_success': 'Финал: Успешная запись'
                }
            else:
                items = {}

            for k, v in items.items():
                kb.add(types.InlineKeyboardButton(v, callback_data=f"edit_{k}"))
            
            kb.add(types.InlineKeyboardButton("🔙 Назад", callback_data="back_to_cats"))
            try:
                bot.edit_message_text("Выберите элемент:", uid, call.message.message_id, reply_markup=kb)
            except:
                bot.send_message(uid, "Выберите элемент:", reply_markup=kb)

        elif uid == ADMIN_ID and call.data == "back_to_cats":
            kb = types.InlineKeyboardMarkup()
            kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="cat_main"))
            kb.add(types.InlineKeyboardButton("🎓 Сценарий Вебинара", callback_data="cat_webinar"))
            kb.add(types.InlineKeyboardButton("📝 Анкета", callback_data="cat_form"))
            bot.edit_message_text("Разделы редактора:", uid, call.message.message_id, reply_markup=kb)

        elif uid == ADMIN_ID and call.data.startswith('edit_'):
            key = call.data.split('edit_')[1]
            user_states[uid] = STATE_ADMIN_EDITING
            user_states[f"{uid}_key"] = key
            
            current_val = get_text(key)
            text_msg = (f"✏️ <b>Редактирование:</b> <code>{key}</code>\n\n"
                        f"Сейчас:\n{current_val}\n\n"
                        f"👇 <b>Отправьте новый текст:</b>")
            bot.send_message(uid, text_msg, parse_mode='HTML')

        elif uid == ADMIN_ID and call.data.startswith('user_'):
            tid = int(call.data.split('user_')[1])
            user_states[uid] = STATE_ADMIN_MESSAGING
            user_states[f"{uid}_target"] = tid
            bot.send_message(uid, f"Напишите сообщение для ID {tid}:")
            
    except Exception as e:
        print(f"ERROR callback: {e}")

# --- ОБРАБОТКА ТЕКСТА ---
@bot.message_handler(content_types=['text'])
def text_listener(message):
    # Игнорируем команды, чтобы они не попадали в этот хендлер
    if message.text.startswith('/'):
        return

    uid = message.chat.id
    text = message.text
    state = user_states.get(uid, STATE_NONE)
    
    print(f"Message from {uid}: {text}, State: {state}") # Лог для отладки

    try:
        # ОТМЕНА
        if text == get_text('btn_cancel') and uid != ADMIN_ID:
            user_states[uid] = STATE_NONE
            bot.send_message(uid, get_text('msg_cancel'), reply_markup=types.ReplyKeyboardRemove())
            time.sleep(0.5)
            bot.send_message(uid, get_text('msg_welcome'), reply_markup=kb_main(), parse_mode='HTML')
            return

        # СТАРТ РЕГИСТРАЦИИ (Кнопка снизу)
        if text == get_text('btn_reply_register'):
            user_data[uid] = {} 
            user_states[uid] = STATE_REG_TIME
            bot.send_message(uid, get_text('q_time'), reply_markup=types.ReplyKeyboardRemove(), parse_mode='HTML')
            return

        # ВОПРОСЫ
        if state == STATE_REG_TIME:
            user_data[uid]['time'] = text
            user_states[uid] = STATE_REG_DATE
            bot.send_message(uid, get_text('q_date'), parse_mode='HTML')
            return

        if state == STATE_REG_DATE:
            user_data[uid]['date'] = text
            user_states[uid] = STATE_REG_PHONE
            bot.send_message(uid, get_text('q_phone'), parse_mode='HTML')
            return

        if state == STATE_REG_PHONE:
            user_data[uid]['phone'] = text
            user_states[uid] = STATE_REG_EMAIL
            bot.send_message(uid, get_text('q_email'), parse_mode='HTML')
            return

        if state == STATE_REG_EMAIL:
            user_data[uid]['email'] = text
            
            d = user_data[uid]
            info = (f"🔥 <b>НОВАЯ ЗАЯВКА</b>\n"
                    f"👤 {message.from_user.first_name} (@{message.from_user.username})\n"
                    f"🕒 {d.get('time')}\n📅 {d.get('date')}\n"
                    f"📱 {d.get('phone')}\n📧 {d.get('email')}")
            
            try:
                bot.send_message(ADMIN_ID, info, parse_mode='HTML')
            except Exception as e:
                print(f"Ошибка отправки админу: {e}")

            mark_enrolled(uid)
            bot.send_message(uid, get_text('msg_success'), parse_mode='HTML')
            user_states[uid] = STATE_NONE
            time.sleep(1.5)
            bot.send_message(uid, get_text('msg_welcome'), reply_markup=kb_main(), parse_mode='HTML')
            return

        # ЛОГИКА АДМИНА
        if uid == ADMIN_ID:
            if text == "🔙 Выход":
                user_states[uid] = STATE_NONE
                bot.send_message(uid, "Выход.", reply_markup=types.ReplyKeyboardRemove())
                start_handler(message) # Возвращаем меню
                return

            if text == "📊 Статистика":
                conn = get_db_connection()
                c1 = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                c2 = conn.execute("SELECT COUNT(*) FROM users WHERE has_enrolled=1").fetchone()[0]
                conn.close()
                bot.send_message(uid, f"👥 Всего: {c1}\n📝 Заявок: {c2}")
                return
            
            if text == "👥 Рассылка":
                conn = get_db_connection()
                users = conn.execute("SELECT user_id, first_name FROM users ORDER BY join_date DESC LIMIT 30").fetchall()
                conn.close()
                kb = types.InlineKeyboardMarkup()
                if users:
                    for u in users:
                        kb.add(types.InlineKeyboardButton(f"{u[1]}", callback_data=f"user_{u[0]}"))
                    bot.send_message(uid, "Кому писать?", reply_markup=kb)
                else:
                    bot.send_message(uid, "Пусто.")
                return

            if text == "✏️ Редактор":
                kb = types.InlineKeyboardMarkup(row_width=1)
                kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="cat_main"))
                kb.add(types.InlineKeyboardButton("🎓 Сценарий Вебинара", callback_data="cat_webinar"))
                kb.add(types.InlineKeyboardButton("📝 Анкета", callback_data="cat_form"))
                bot.send_message(uid, "Выберите раздел:", reply_markup=kb)
                return

            if state == STATE_ADMIN_EDITING:
                k = user_states.get(f"{uid}_key")
                set_text(k, text)
                bot.send_message(uid, f"✅ Сохранено: <b>{k}</b>", parse_mode='HTML')
                user_states[uid] = STATE_NONE
                # Возвращаем меню редактора
                kb = types.InlineKeyboardMarkup(row_width=1)
                kb.add(types.InlineKeyboardButton("🏠 Главное меню", callback_data="cat_main"))
                kb.add(types.InlineKeyboardButton("🎓 Сценарий Вебинара", callback_data="cat_webinar"))
                kb.add(types.InlineKeyboardButton("📝 Анкета", callback_data="cat_form"))
                bot.send_message(uid, "Дальше?", reply_markup=kb)
                return

            if state == STATE_ADMIN_MESSAGING:
                tid = user_states.get(f"{uid}_target")
                try:
                    bot.send_message(tid, f"📩 <b>Support:</b>\n{text}", parse_mode='HTML')
                    bot.send_message(uid, "✅ Отправлено.", reply_markup=kb_admin())
                except Exception as e:
                    bot.send_message(uid, f"❌ Ошибка: {e}")
                user_states[uid] = STATE_NONE
                
    except Exception as e:
        print(f"Ошибка text_listener: {e}")

# ================= ЗАПУСК =================

if __name__ == '__main__':
    print("🚀 Бот запускается (Synchronous mode)...")
    init_db()
    
    # Сброс вебхуков
    bot.remove_webhook()
    
    # Бесконечный цикл опроса
    try:
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
    except Exception as e:
        print(f"CRITICAL ERROR: {e}")