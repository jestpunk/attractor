import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackContext
import json
import os
from datetime import datetime, time
import schedule
import time as time_module
from threading import Thread
from dotenv import load_dotenv

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Файл для хранения данных
DATA_FILE = "sources.txt"

# Режимы отправки
SENDING_MODES = {
    "daily": "📅 Каждый день",
    "weekly": "📆 Каждую неделю (понедельник)",
    "monthly": "🗓️ Каждый месяц (1 число)"
}

class UserData:
    def __init__(self):
        self.channels = []
        self.notification_time = {"hour": 9, "minute": 0}
        self.sending_mode = "daily"  # daily, weekly, monthly

def load_data():
    """Загрузка данных из файла"""
    global user_data
    user_data = {}
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                for user_id, user_info in data.items():
                    user_data_obj = UserData()
                    user_data_obj.channels = user_info.get('channels', [])
                    user_data_obj.notification_time = user_info.get('notification_time', {"hour": 9, "minute": 0})
                    user_data_obj.sending_mode = user_info.get('sending_mode', "daily")
                    user_data[int(user_id)] = user_data_obj
        except Exception as e:
            logger.error(f"Ошибка загрузки данных: {e}")
            user_data = {}

def save_data():
    """Сохранение данных в файл"""
    try:
        data_to_save = {}
        for user_id, user_data_obj in user_data.items():
            data_to_save[str(user_id)] = {
                'channels': user_data_obj.channels,
                'notification_time': user_data_obj.notification_time,
                'sending_mode': user_data_obj.sending_mode
            }
        
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data_to_save, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Ошибка сохранения данных: {e}")

def get_user_data(user_id):
    """Получение данных пользователя"""
    if user_id not in user_data:
        user_data[user_id] = UserData()
    return user_data[user_id]

def get_main_keyboard():
    """Клавиатура основного меню"""
    keyboard = [
        [KeyboardButton("📺 Добавить канал"), KeyboardButton("👁️ Посмотреть список")],
        [KeyboardButton("🗑️ Удалить канал"), KeyboardButton("⏰ Настроить отправку")],
        [KeyboardButton("ℹ️ Помощь")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_sending_mode_keyboard():
    """Клавиатура выбора режима отправки"""
    keyboard = [
        [KeyboardButton(SENDING_MODES["daily"])],
        [KeyboardButton(SENDING_MODES["weekly"])],
        [KeyboardButton(SENDING_MODES["monthly"])],
        [KeyboardButton("🔙 Назад")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_back_keyboard():
    """Клавиатура с кнопкой Назад"""
    return ReplyKeyboardMarkup([[KeyboardButton("🔙 Назад")]], resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user = update.effective_user
    await update.message.reply_html(
        rf"Привет {user.mention_html()}! Я Аттрактор — твой помощник по мониторингу каналов! 🎡",
        reply_markup=get_main_keyboard()
    )
    await help_command(update, context)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показ справки"""
    help_text = """
🤖 *Команды Аттрактора:*

📺 *Добавить канал* - добавить новый канал для мониторинга
👁️ *Посмотреть список* - показать все отслеживаемые каналы
🗑️ *Удалить канал* - удалить канал из списка
⏰ *Настроить отправку* - установить время и режим отправки

*Режимы отправки:*
📅 *Каждый день* - посты приходят ежедневно
📆 *Каждую неделю* - посты приходят по понедельникам
🗓️ *Каждый месяц* - посты приходят 1 числа каждого месяца

*Как добавить канал:*
1. Нажмите "📺 Добавить канал"
2. Отправьте название канала или его ссылку
3. Канал будет добавлен в ваш список!
"""
    await update.message.reply_text(help_text, reply_markup=get_main_keyboard())

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка текстовых сообщений"""
    text = update.message.text
    user_id = update.effective_user.id
    user_data_obj = get_user_data(user_id)

    # Проверяем состояния пользователя в первую очередь
    if context.user_data.get('awaiting_time'):
        # Обработка установки времени
        await process_time_input(update, user_data_obj, text)
        context.user_data['awaiting_time'] = False
        return
        
    elif context.user_data.get('awaiting_channel'):
        # Обработка добавления канала
        await add_channel(update, user_data_obj, text)
        context.user_data['awaiting_channel'] = False
        return
        
    elif context.user_data.get('awaiting_deletion'):
        # Обработка удаления канала
        await delete_channel(update, user_data_obj, text)
        context.user_data['awaiting_deletion'] = False
        return

    # Обработка основных команд
    if text == "📺 Добавить канал":
        context.user_data['awaiting_channel'] = True
        await update.message.reply_text(
            "Отправьте название канала или ссылку на него:",
            reply_markup=get_back_keyboard()
        )
        
    elif text == "👁️ Посмотреть список":
        await show_channels(update, user_data_obj)
        
    elif text == "🗑️ Удалить канал":
        await show_channels_for_deletion(update, user_data_obj)
        
    elif text == "⏰ Настроить отправку":
        await set_notification_settings(update, context)
        
    elif text == "ℹ️ Помощь":
        await help_command(update, context)
        
    elif text == "🔙 Назад":
        await update.message.reply_text(
            "Возвращаемся в главное меню!",
            reply_markup=get_main_keyboard()
        )
        
    # Обработка выбора режима отправки
    elif text in SENDING_MODES.values():
        await process_sending_mode_selection(update, user_data_obj, text, context)
        
    else:
        await update.message.reply_text(
            "Я не понял ваше сообщение. Используйте кнопки ниже или команду /help",
            reply_markup=get_main_keyboard()
        )

async def set_notification_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Настройка времени и режима отправки"""
    user_id = update.effective_user.id
    user_data_obj = get_user_data(user_id)
    
    current_time = user_data_obj.notification_time
    current_mode = SENDING_MODES[user_data_obj.sending_mode]
    time_str = f"{current_time['hour']:02d}:{current_time['minute']:02d}"
    
    await update.message.reply_text(
        f"⏰ *Текущие настройки отправки:*\n"
        f"🕒 Время: {time_str}\n"
        f"📋 Режим: {current_mode}\n\n"
        f"Выберите режим отправки:",
        reply_markup=get_sending_mode_keyboard()
    )

async def process_sending_mode_selection(update: Update, user_data_obj: UserData, selected_mode_text: str, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора режима отправки"""
    # Находим ключ режима по тексту
    mode_key = None
    for key, value in SENDING_MODES.items():
        if value == selected_mode_text:
            mode_key = key
            break
    
    if mode_key:
        user_data_obj.sending_mode = mode_key
        save_data()
        
        # Устанавливаем флаг ожидания времени
        context.user_data['awaiting_time'] = True
        
        await update.message.reply_text(
            f"✅ Режим отправки установлен: {selected_mode_text}\n\n"
            f"Теперь укажите время отправки в формате ЧЧ:ММ (например, 09:00 или 18:30):",
            reply_markup=get_back_keyboard()
        )
    else:
        await update.message.reply_text(
            "❌ Ошибка выбора режима",
            reply_markup=get_main_keyboard()
        )

async def add_channel(update: Update, user_data_obj: UserData, channel_name: str):
    """Добавление канала в список"""
    channel_name = channel_name.strip()
    
    if not channel_name:
        await update.message.reply_text(
            "Название канала не может быть пустым!",
            reply_markup=get_main_keyboard()
        )
        return
        
    if channel_name in user_data_obj.channels:
        await update.message.reply_text(
            f"Канал '{channel_name}' уже есть в вашем списке!",
            reply_markup=get_main_keyboard()
        )
        return
        
    user_data_obj.channels.append(channel_name)
    save_data()
    
    await update.message.reply_text(
        f"✅ Канал '{channel_name}' успешно добавлен!",
        reply_markup=get_main_keyboard()
    )

async def show_channels(update: Update, user_data_obj: UserData):
    """Показ списка каналов"""
    if not user_data_obj.channels:
        await update.message.reply_text(
            "📭 Ваш список каналов пуст.\n\nИспользуйте '📺 Добавить канал', чтобы добавить первый канал.",
            reply_markup=get_main_keyboard()
        )
        return
        
    channels_list = "\n".join([f"• {channel}" for channel in user_data_obj.channels])
    notification_time = user_data_obj.notification_time
    time_str = f"{notification_time['hour']:02d}:{notification_time['minute']:02d}"
    mode_text = SENDING_MODES[user_data_obj.sending_mode]
    
    message = (
        f"📋 *Ваши каналы:*\n\n{channels_list}\n\n"
        f"⏰ *Настройки отправки:*\n"
        f"🕒 Время: {time_str}\n"
        f"📋 Режим: {mode_text}"
    )
    
    await update.message.reply_text(
        message,
        reply_markup=get_main_keyboard()
    )

async def show_channels_for_deletion(update: Update, user_data_obj: UserData):
    """Показ каналов для удаления"""
    if not user_data_obj.channels:
        await update.message.reply_text(
            "📭 Нечего удалять — список каналов пуст!",
            reply_markup=get_main_keyboard()
        )
        return
        
    channels_list = "\n".join([f"{i+1}. {channel}" for i, channel in enumerate(user_data_obj.channels)])
    
    await update.message.reply_text(
        f"🗑️ *Выберите номер канала для удаления:*\n\n{channels_list}\n\nОтправьте номер канала, который хотите удалить:",
        reply_markup=get_back_keyboard()
    )
    update.message._context.user_data['awaiting_deletion'] = True

async def delete_channel(update: Update, user_data_obj: UserData, input_text: str):
    """Удаление канала из списка"""
    try:
        channel_num = int(input_text.strip())
        if 1 <= channel_num <= len(user_data_obj.channels):
            removed_channel = user_data_obj.channels.pop(channel_num - 1)
            save_data()
            await update.message.reply_text(
                f"✅ Канал '{removed_channel}' удален из списка!",
                reply_markup=get_main_keyboard()
            )
        else:
            await update.message.reply_text(
                f"❌ Неверный номер! Введите число от 1 до {len(user_data_obj.channels)}",
                reply_markup=get_main_keyboard()
            )
    except ValueError:
        await update.message.reply_text(
            "❌ Пожалуйста, введите номер канала (число)!",
            reply_markup=get_main_keyboard()
        )

async def process_time_input(update: Update, user_data_obj: UserData, time_input: str):
    """Обработка ввода времени"""
    try:
        # Убираем возможные пробелы
        time_input = time_input.strip()
        
        # Проверяем разные форматы времени
        if ':' in time_input:
            time_parts = time_input.split(':')
        else:
            # Если нет двоеточия, пробуем разделить по другим символам или считать как целое число
            if len(time_input) == 4 and time_input.isdigit():
                # Формат 0900 -> 09:00
                time_parts = [time_input[:2], time_input[2:]]
            else:
                raise ValueError("Неверный формат")
        
        if len(time_parts) != 2:
            raise ValueError("Неверный формат")
            
        hour = int(time_parts[0])
        minute = int(time_parts[1])
        
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError("Неверное время")
            
        user_data_obj.notification_time = {"hour": hour, "minute": minute}
        save_data()
        
        mode_text = SENDING_MODES[user_data_obj.sending_mode]
        
        await update.message.reply_text(
            f"✅ Настройки отправки обновлены!\n\n"
            f"📋 Режим: {mode_text}\n"
            f"🕒 Время: {hour:02d}:{minute:02d}\n\n"
            f"Посты будут приходить согласно выбранному режиму.",
            reply_markup=get_main_keyboard()
        )
        
    except ValueError as e:
        await update.message.reply_text(
            "❌ Неверный формат времени!\n\n"
            "Пожалуйста, введите время в формате ЧЧ:ММ\n"
            "Например: 09:00 или 18:30\n"
            "Или: 0900 или 1830",
            reply_markup=get_main_keyboard()
        )

def should_send_posts(sending_mode, last_sent_date):
    """Определяет, нужно ли отправлять посты в зависимости от режима"""
    now = datetime.now()
    
    if sending_mode == "daily":
        # Отправляем каждый день
        if last_sent_date is None or last_sent_date.date() < now.date():
            return True
    
    elif sending_mode == "weekly":
        # Отправляем по понедельникам
        if now.weekday() == 0:  # 0 = понедельник
            if last_sent_date is None or last_sent_date.date() < now.date():
                return True
    
    elif sending_mode == "monthly":
        # Отправляем 1 числа каждого месяца
        if now.day == 1:
            if last_sent_date is None or last_sent_date.month < now.month or last_sent_date.year < now.year:
                return True
    
    return False

def main():
    """Запуск бота"""
    # Загрузка данных
    load_data()
    
    load_dotenv()
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    
    # Создание приложения
    application = Application.builder().token(BOT_TOKEN).build()

    # Добавление обработчиков
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Запуск бота
    print("Бот Аттрактор запущен! 🎡")
    application.run_polling()

if __name__ == '__main__':
    main()