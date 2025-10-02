"""
Тестовый скрипт для проверки системы сбора trades и агрегации в свечи.

Запускает систему на короткое время и выводит статистику.
"""

import logging
import time
from src.binance.candle_integration import CandleIntegration

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_candle_system():
    """Тестирование системы агрегации свечей."""
    logger.info("Запуск теста системы агрегации свечей...")
    
    # Создаем интеграцию свечей
    integration = CandleIntegration(
        interval_seconds=10,
        max_candles_per_symbol=100,
        data_dir="data/test_candles",
        save_interval=30,
        auto_save=True
    )
    
    try:
        # Инициализируем компоненты
        integration.initialize()
        logger.info("Компоненты инициализированы")
        
        # Добавляем тестовые trades
        symbols = ["BTCUSDT", "ETHUSDT"]
        base_timestamp = int(time.time() * 1000)
        
        # Добавляем trades для BTCUSDT
        for i in range(5):
            price = 50000.0 + i * 100
            quantity = 1.0 + i * 0.1
            timestamp = base_timestamp + i * 1000
            
            integration.add_trade(symbols[0], price, quantity, timestamp)
            logger.info(f"Добавлен trade для {symbols[0]}: цена={price}, количество={quantity}")
        
        # Добавляем trades для ETHUSDT
        for i in range(3):
            price = 3000.0 + i * 50
            quantity = 10.0 + i * 1.0
            timestamp = base_timestamp + i * 1000
            
            integration.add_trade(symbols[1], price, quantity, timestamp)
            logger.info(f"Добавлен trade для {symbols[1]}: цена={price}, количество={quantity}")
        
        # Добавляем trades в следующем интервале (через 10 секунд)
        next_timestamp = base_timestamp + 10000
        
        integration.add_trade(symbols[0], 50500.0, 1.5, next_timestamp)
        logger.info(f"Добавлен trade для {symbols[0]} в следующем интервале")
        
        integration.add_trade(symbols[1], 3150.0, 12.0, next_timestamp)
        logger.info(f"Добавлен trade для {symbols[1]} в следующем интервале")
        
        # Ждем немного для обработки
        time.sleep(2)
        
        # Получаем статистику
        stats = integration.get_storage_stats()
        logger.info(f"Статистика хранения: {stats}")
        
        # Получаем последние свечи
        for symbol in symbols:
            latest_candles = integration.get_latest_candles(symbol, 3)
            logger.info(f"Последние свечи для {symbol}:")
            for candle in latest_candles:
                logger.info(f"  {candle.timestamp}: O={candle.open}, H={candle.high}, "
                           f"L={candle.low}, C={candle.close}, V={candle.volume}")
        
        # Принудительно сохраняем данные
        saved_counts = integration.force_save()
        logger.info(f"Сохранено свечей: {saved_counts}")
        
        logger.info("Тест системы агрегации свечей завершен успешно")
        return True
        
    except Exception as e:
        logger.error(f"Ошибка при тестировании системы: {e}")
        return False
        
    finally:
        # Завершаем работу компонентов
        integration.shutdown()
        logger.info("Компоненты остановлены")


if __name__ == "__main__":
    success = test_candle_system()
    if success:
        print("Тест пройден успешно")
    else:
        print("Тест завершен с ошибкой")