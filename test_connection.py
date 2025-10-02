"""
Простой тест подключения к Binance WebSocket.
"""

import logging
import time
from src.binance.client import BinanceWebSocketClient

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def message_handler(data):
    """Простой обработчик сообщений."""
    logger.info(f"Получено сообщение: {data}")

def main():
    """Основная функция."""
    logger.info("Тест подключения к Binance WebSocket...")
    
    client = BinanceWebSocketClient()
    client.add_callback('trade', message_handler)
    
    if client.connect():
        logger.info("Подключение успешно установлено")
        
        # Подписка на один символ для теста
        client.subscribe_to_trades(['BTCUSDT'])
        logger.info("Ожидание данных...")
        
        # Ожидание сообщений
        for i in range(10):
            time.sleep(1)
            logger.info(f"Ожидание... {i+1}/10")
        
        # Ожидание сообщений
        time.sleep(10)
        
        client.close()
    else:
        logger.error("Не удалось подключиться")

if __name__ == "__main__":
    main()