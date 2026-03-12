import logging
from flask import Flask, request, jsonify
import telegram
from telegram.ext import Dispatcher, CommandHandler, MessageHandler, Filters, ConversationHandler
import re
import os

# Настройка логирования
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация Flask
app = Flask(__name__)

# ================ ДАННЫЕ БОТА ================
# ВАЖНО: Замените эти значения на свои!
TOKEN = "8607427844:AAFloUJdBWJConJPBpPABuUQOXdjo1qRS44"  # Ваш токен
GROUP_ID = -1003759188641  # Ваш ID группы

# Инициализация бота
bot = telegram.Bot(token=TOKEN)

# Состояния для разговоров
STATE_PHONE = 1
STATE_AMOUNT = 2
STATE_WITHDRAW_PHONE = 3
STATE_WITHDRAW_AMOUNT = 4
STATE_WITHDRAW_RECEIPT = 5

# Хранилище данных пользователей
user_data = {}

def validate_parikara_id(text):
    """Проверяет, что введены только цифры"""
    return re.match(r'^\d+$', text) is not None

def validate_amount(text):
    """Проверяет сумму (минимум 30 TMT)"""
    if re.match(r'^\d+$', text):
        amount = int(text)
        if amount >= 30:
            return True
    return False

def validate_phone(text):
    """Проверяет номер телефона (+993 и 8 цифр)"""
    clean_text = re.sub(r'[\s\-\(\)]', '', text)
    if re.match(r'^\+993\d{8}$', clean_text):
        return True
    elif re.match(r'^993\d{8}$', clean_text):
        return True
    elif re.match(r'^\d{8}$', clean_text):
        return True
    return False

def format_phone(text):
    """Приводит номер к формату +993XXXXXXXX"""
    clean_text = re.sub(r'[\s\-\(\)]', '', text)
    if re.match(r'^\d{8}$', clean_text):
        return f"+993{clean_text}"
    elif re.match(r'^993\d{8}$', clean_text):
        return f"+{clean_text}"
    return clean_text

def start(update, context):
    """Обработчик команды /start"""
    user = update.effective_user
    keyboard = [
        [telegram.KeyboardButton("💰 Hasaby doldurmak")],
        [telegram.KeyboardButton("💸 Pul çykarmak")]
    ]
    reply_markup = telegram.ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    welcome_text = (
        f"Hoş geldiňiz, {user.first_name}! 🤖\n\n"
        "Astra Kassa botyna hoş geldiňiz.\n"
        "Hasaby doldurmak ýa-da pul çykarmak üçin aşakdaky düwmeleri ulanyň."
    )
    
    update.message.reply_text(welcome_text, reply_markup=reply_markup)
    return ConversationHandler.END

def deposit_start(update, context):
    """Начало пополнения"""
    user_id = update.effective_user.id
    user_data[user_id] = {'action': 'deposit'}
    update.message.reply_text("🔑 Parikara ID-nizi ýazyň:\n(Diňe sanlar)")
    return STATE_PHONE

def deposit_phone(update, context):
    """Получение ID для пополнения"""
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    if validate_parikara_id(text):
        user_data[user_id]['parikara_id'] = text
        update.message.reply_text(
            f"✅ ID kabul edildi: {text}\n\n"
            "💵 Näçe TMT doldurmaly?\n"
            "(Iň az 30 TMT, diňe san)"
        )
        return STATE_AMOUNT
    else:
        update.message.reply_text("❌ Ýalňyş! Diňe san giriziň.\nParikara ID-nizi täzeden ýazyň:")
        return STATE_PHONE

def deposit_amount(update, context):
    """Получение суммы пополнения"""
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    if validate_amount(text):
        amount = text
        user_data[user_id]['amount'] = amount
        
        user = update.effective_user
        username = user.username or "ýok"
        
        group_message = (
            f"🟢 TÄZE HAÝYŞ: HASABY DOLDURMAK\n\n"
            f"Ulanyjy: @{username}\n"
            f"ID: {user_data[user_id]['parikara_id']}\n"
            f"Summa: {amount} TMT"
        )
        
        bot.send_message(chat_id=GROUP_ID, text=group_message)
        
        update.message.reply_text(
            "✅ Haýyşyňyz kabul edildi!\n\n"
            "📞 Töleg maglumatlary 10 minudyň içinde ugradylar.\n"
            "Tölegiňizi geçireniňizden soň, skrinşoty ugratmagy unutmaň."
        )
        
        del user_data[user_id]
        return ConversationHandler.END
    else:
        update.message.reply_text("❌ Ýalňyş summa! Iň az 30 TMT bolmaly.\nTäzeden ýazyň:")
        return STATE_AMOUNT

def withdraw_start(update, context):
    """Начало вывода средств"""
    user_id = update.effective_user.id
    user_data[user_id] = {'action': 'withdraw'}
    update.message.reply_text("🔑 Parikara ID-nizi ýazyň:\n(Diňe sanlar)")
    return STATE_WITHDRAW_PHONE

def withdraw_phone(update, context):
    """Получение ID для вывода"""
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    if validate_parikara_id(text):
        user_data[user_id]['parikara_id'] = text
        update.message.reply_text(
            f"✅ ID kabul edildi: {text}\n\n"
            "💵 Näçe TMT çykarmaly?\n(Diňe san)"
        )
        return STATE_WITHDRAW_AMOUNT
    else:
        update.message.reply_text("❌ Ýalňyş! Diňe san giriziň.\nParikara ID-nizi täzeden ýazyň:")
        return STATE_WITHDRAW_PHONE

def withdraw_amount(update, context):
    """Получение суммы вывода"""
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    if re.match(r'^\d+$', text):
        amount = text
        user_data[user_id]['amount'] = amount
        update.message.reply_text(
            f"✅ Summa kabul edildi: {amount} TMT\n\n"
            "📞 Telefon nomeriňizi ýazyň:\n"
            "(Mysal: +99365123456 ýa-da 65123456)"
        )
        return STATE_WITHDRAW_RECEIPT
    else:
        update.message.reply_text("❌ Ýalňyş! Diňe san giriziň.\nTäzeden ýazyň:")
        return STATE_WITHDRAW_AMOUNT

def withdraw_receipt(update, context):
    """Получение номера телефона для вывода"""
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    if validate_phone(text):
        phone = format_phone(text)
        user = update.effective_user
        username = user.username or "ýok"
        
        group_message = (
            f"🔴 TÄZE HAÝYŞ: PUL ÇYKARMAK\n\n"
            f"Ulanyjy: @{username}\n"
            f"ID: {user_data[user_id]['parikara_id']}\n"
            f"Summa: {user_data[user_id]['amount']} TMT\n"
            f"Telefon: {phone}"
        )
        
        bot.send_message(chat_id=GROUP_ID, text=group_message)
        
        update.message.reply_text(
            "✅ Haýyşyňyz kabul edildi!\n\n"
            "💸 Pul çykarmak haýyşyňyz işlenilýär.\n"
            "Administratorlar tizara habarlaşarlar."
        )
        
        del user_data[user_id]
        return ConversationHandler.END
    else:
        update.message.reply_text(
            "❌ Ýalňyş telefon nomeri!\n"
            "Dogry format: +99365123456 ýa-da 65123456\n"
            "Täzeden ýazyň:"
        )
        return STATE_WITHDRAW_RECEIPT

def cancel(update, context):
    """Отмена действия"""
    user_id = update.effective_user.id
    if user_id in user_data:
        del user_data[user_id]
    update.message.reply_text("❌ Amal ýatyryldy.\nTäzeden başlamak üçin /start basyň.")
    return ConversationHandler.END

def handle_screenshot(update, context):
    """Обработка скриншотов"""
    if update.message.photo:
        photo = update.message.photo[-1]
        file_id = photo.file_id
        user = update.effective_user
        username = user.username or "ýok"
        
        bot.send_photo(
            chat_id=GROUP_ID, 
            photo=file_id,
            caption=f"🖼 TÄZE SKRINŞOT\n\nUlanyjy: @{username}"
        )
        update.message.reply_text("✅ Skrinşot kabul edildi!")
    else:
        update.message.reply_text("❌ Surat ugradyň!")

def handle_group_messages(update, context):
    """Обработка сообщений из группы"""
    if update.message.chat_id == GROUP_ID:
        if update.message.reply_to_message:
            original_text = update.message.reply_to_message.text or ""
            
            match = re.search(r'ID: (\d+)', original_text)
            if match:
                user_id = int(match.group(1))
                admin_message = update.message.text.strip()
                
                if validate_phone(admin_message):
                    phone = format_phone(admin_message)
                    bot.send_message(
                        chat_id=user_id,
                        text=(
                            f"📞 Töleg maglumatlary:\n\n"
                            f"Pul geçirmeli nomer:\n"
                            f"{phone}\n\n"
                            f"Pul geçireniňizden soň, skrinşoty ugradyň."
                        )
                    )
                    update.message.reply_text("✅ Nomer ulanyja ugradyldy")
                
                elif "Pul geçirildi" in admin_message or "tassyklan" in admin_message.lower():
                    bot.send_message(
                        chat_id=user_id,
                        text="✅ Pul geçirildi! Tassyklama üçin administratorlar bilen habarlaşyň."
                    )
                    update.message.reply_text("✅ Ulanyja habar ugradyldy")

# ================ НАСТРОЙКА ОБРАБОТЧИКОВ ================

# Создаём диспетчер
dispatcher = Dispatcher(bot, None, workers=4)

# Диалог пополнения
deposit_handler = ConversationHandler(
    entry_points=[MessageHandler(Filters.regex('^💰 Hasaby doldurmak$'), deposit_start)],
    states={
        STATE_PHONE: [MessageHandler(Filters.text & ~Filters.command, deposit_phone)],
        STATE_AMOUNT: [MessageHandler(Filters.text & ~Filters.command, deposit_amount)],
    },
    fallbacks=[CommandHandler('cancel', cancel)]
)

# Диалог вывода
withdraw_handler = ConversationHandler(
    entry_points=[MessageHandler(Filters.regex('^💸 Pul çykarmak$'), withdraw_start)],
    states={
        STATE_WITHDRAW_PHONE: [MessageHandler(Filters.text & ~Filters.command, withdraw_phone)],
        STATE_WITHDRAW_AMOUNT: [MessageHandler(Filters.text & ~Filters.command, withdraw_amount)],
        STATE_WITHDRAW_RECEIPT: [MessageHandler(Filters.text & ~Filters.command, withdraw_receipt)],
    },
    fallbacks=[CommandHandler('cancel', cancel)]
)

# Добавляем все обработчики
dispatcher.add_handler(CommandHandler('start', start))
dispatcher.add_handler(deposit_handler)
dispatcher.add_handler(withdraw_handler)
dispatcher.add_handler(MessageHandler(Filters.photo, handle_screenshot))
dispatcher.add_handler(MessageHandler(Filters.chat(GROUP_ID) & Filters.text, handle_group_messages))

# ================ ВЕБХУК ================

@app.route('/webhook', methods=['POST'])
def webhook():
    """Точка входа для вебхуков Telegram"""
    update = telegram.Update.de_json(request.get_json(force=True), bot)
    dispatcher.process_update(update)
    return jsonify({'status': 'ok'})

@app.route('/')
def index():
    return 'Astra Kassa Bot is running!'

# ================ ЗАПУСК ================

if __name__ == '__main__':
    # Запускаем на всех интерфейсах
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)