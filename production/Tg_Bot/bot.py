import asyncio
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import aiohttp
import json

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Конфигурация
API_URL = "http://localhost:8000"  # URL вашего FastAPI приложения
BOT_TOKEN = "iriririri"  # Замените на токен вашего бота

class HSClassifierBot:
    def __init__(self, api_url: str):
        self.api_url = api_url
        self.session = None

    async def init_session(self):
        """Инициализация aiohttp сессии"""
        if self.session is None:
            self.session = aiohttp.ClientSession()

    async def close_session(self):
        """Закрытие сессии"""
        if self.session:
            await self.session.close()

    async def classify_text(self, text: str) -> dict:
        """Отправка запроса к API для классификации"""
        await self.init_session()
        
        try:
            async with self.session.post(
                f"{self.api_url}/classify",
                json={"text": text},
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                
                if response.status == 200:
                    return await response.json()
                else:
                    error_text = await response.text()
                    logger.error(f"API error: {response.status} - {error_text}")
                    return None
                    
        except aiohttp.ClientError as e:
            logger.error(f"Connection error: {e}")
            return None
        except asyncio.TimeoutError:
            logger.error("Request timeout")
            return None

    async def get_hs_codes(self) -> list:
        """Получение списка HS кодов"""
        await self.init_session()
        
        try:
            async with self.session.get(f"{self.api_url}/hs-codes") as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("hs_codes", [])
                return []
        except Exception as e:
            logger.error(f"Error getting HS codes: {e}")
            return []

    async def health_check(self) -> bool:
        """Проверка здоровья API"""
        await self.init_session()
        
        try:
            async with self.session.get(f"{self.api_url}/health") as response:
                return response.status == 200
        except Exception:
            return False

# Создаем экземпляр бота
bot = HSClassifierBot(API_URL)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user = update.effective_user
    welcome_text = f"""
👋 Привет, {user.first_name}!

Я бот для классификации товаров по HS кодам.

📌 <b>Доступные команды:</b>
/start - Начало работы
/help - Помощь
/hs_codes - Список всех HS кодов
/health - Проверка статуса API

📝 <b>Просто отправьте мне описание товара</b>, и я определю наиболее подходящие HS коды.

Пример: "электрический чайник из нержавеющей стали мощностью 1500Вт"
    """
    await update.message.reply_html(welcome_text)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = """
📖 <b>Помощь по использованию бота</b>

<b>Как использовать:</b>
1. Просто отправьте текстовое описание товара
2. Бот обработает текст и вернет топ-5 наиболее вероятных HS кодов
3. Для каждого кода будет указана вероятность соответствия

<b>Примеры запросов:</b>
• "электрический чайник"
• "хлопковая футболка детская"
• "смартфон samsung galaxy"
• "деревянный стол офисный"

<b>Команды:</b>
/start - Начало работы
/hs_codes - Показать все доступные HS коды
/health - Проверка статуса системы
    """
    await update.message.reply_html(help_text)

async def hs_codes_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /hs_codes"""
    await update.message.reply_text("🔄 Загружаю список HS кодов...")
    
    hs_codes = await bot.get_hs_codes()
    
    if hs_codes:
        # Разбиваем на части, чтобы избежать ограничения длины сообщения
        chunk_size = 50
        total_codes = len(hs_codes)
        
        for i in range(0, len(hs_codes), chunk_size):
            chunk = hs_codes[i:i + chunk_size]
            codes_text = "\n".join(chunk)
            message = f"📋 HS коды (часть {i//chunk_size + 1}/{(total_codes-1)//chunk_size + 1}):\n\n{codes_text}"
            await update.message.reply_text(message)
    else:
        await update.message.reply_text("❌ Не удалось загрузить список HS кодов")

async def health_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /health"""
    is_healthy = await bot.health_check()
    
    if is_healthy:
        hs_codes = await bot.get_hs_codes()
        status_text = f"""
✅ <b>Система работает нормально</b>

📊 Статистика:
• API доступен: ✅
• Количество HS кодов: {len(hs_codes) if hs_codes else 'N/A'}
        """
    else:
        status_text = "❌ <b>API недоступен</b>\n\nПопробуйте позже или свяжитесь с администратором."
    
    await update.message.reply_html(status_text)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик текстовых сообщений"""
    user_text = update.message.text
    
    if not user_text.strip():
        await update.message.reply_text("❌ Пожалуйста, введите описание товара")
        return

    # Показываем индикатор набора
    await update.message.chat.send_action(action="typing")
    
    # Отправляем запрос к API
    result = await bot.classify_text(user_text)
    
    if result is None:
        await update.message.reply_text("❌ Ошибка при обращении к сервису классификации. Попробуйте позже.")
        return
    
    if "predictions" not in result or not result["predictions"]:
        await update.message.reply_text("❌ Не удалось классифицировать текст. Попробуйте другое описание.")
        return
    
    # Форматируем ответ
    response_text = f"📦 <b>Результаты классификации</b>\n\n"
    response_text += f"📝 <b>Входной текст:</b>\n{user_text}\n\n"
    response_text += "🏆 <b>Топ-5 HS кодов:</b>\n\n"
    
    for pred in result["predictions"]:
        prob_percent = pred["probability"] * 100
        response_text += f"{pred['rank']}. <b>{pred['hs_code']}</b> - {prob_percent:.2f}%\n"
    
    response_text += f"\n💡 <i>Всего доступно HS кодов: {len(await bot.get_hs_codes())}</i>"
    
    await update.message.reply_html(response_text)

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Exception while handling an update: {context.error}")
    
    if update and update.effective_message:
        await update.effective_message.reply_text(
            "❌ Произошла внутренняя ошибка. Пожалуйста, попробуйте позже."
        )

def main():
    """Основная функция запуска бота"""
    # Создаем приложение
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Добавляем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("hs_codes", hs_codes_command))
    application.add_handler(CommandHandler("health", health_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Обработчик ошибок
    application.add_error_handler(error_handler)
    
    # Запускаем бота
    print("🤖 Бот запущен...")
    application.run_polling()

async def shutdown():
    """Корректное завершение работы"""
    await bot.close_session()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n🛑 Остановка бота...")
        asyncio.run(shutdown())