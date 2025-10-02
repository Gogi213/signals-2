"""
Основной скрипт для HFT системы: сбор trades и агрегация в свечи.

Интегрирует сбор данных с Binance и их агрегацию в 10-секундные OHLCV свечи.
Следует принципам из code-expert.md: простота, минимальные зависимости.
"""

import logging
import signal
import sys
import time
from src.binance.collector import TradeCollector
from src.binance.candle_integration import CandleIntegration

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('hft_system.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Глобальные переменные для управления остановкой
trade_collector = None
candle_integration = None


def signal_handler(sig, frame):
    """Обработчик сигнала для корректной остановки."""
    logger.info(f"Получен сигнал {sig}, завершение работы...")
    shutdown_system()
    sys.exit(0)


def shutdown_system():
    """Корректное завершение работы системы."""
    global trade_collector, candle_integration
    
    # Останавливаем сбор trades
    if trade_collector:
        trade_collector.stop_collection()
        logger.info("Сбор trades остановлен")
    
    # Останавливаем и сохраняем компоненты свечей
    if candle_integration:
        candle_integration.shutdown()
        candle_integration.force_save()
        
        # Вывод статистики
        stats = candle_integration.get_storage_stats()
        logger.info(f"Статистика хранения свечей: {stats}")
        
        logger.info("Компоненты свечей остановлены")


def trade_handler(trade):
    """Обработчик trades для передачи в агрегатор свечей."""
    try:
        # Добавляем trade в агрегатор свечей
        symbol = trade['symbol']
        price = trade['price']
        quantity = trade['quantity']
        timestamp = trade['time']
        
        success = candle_integration.add_trade(symbol, price, quantity, timestamp)
        if not success:
            logger.warning(f"Не удалось обработать trade для {symbol}")
    except Exception as e:
        logger.error(f"Ошибка при обработке trade: {e}")


def main():
    """Основная функция."""
    global trade_collector, candle_integration
    
    # Регистрация обработчика сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    logger.info("Запуск HFT системы: сбор trades и агрегация в свечи")
    
    try:
        # Создание интеграции свечей
        candle_integration = CandleIntegration(
            interval_seconds=10,
            max_candles_per_symbol=1000,
            data_dir="data/candles",
            save_interval=60,
            auto_save=True
        )
        
        # Инициализация компонентов свечей
        candle_integration.initialize()
        logger.info("Компоненты свечей инициализированы")
        
        # Создание сборщика trades
        trade_collector = TradeCollector(
            min_volume_usd=100_000_000,  # Фильтр по объему >100млн$
            save_to_file=False  # Не сохраняем trades в файлы, только агрегируем в свечи
        )
        
        # Добавление обработчика trades
        trade_collector.add_trade_callback(trade_handler)
        
        # Запуск сбора данных
        if trade_collector.start_collection():
            logger.info(f"Сбор данных запущен для {trade_collector.get_symbols_count()} инструментов")
            
            # Бесконечный цикл работы
            while trade_collector.is_running:
                time.sleep(5)  # Пауза для снижения нагрузки
                
                # Периодически выводим краткую статистику
                if time.time() % 60 < 5:  # Примерно каждую минуту
                    symbols = candle_integration.get_all_symbols()
                    if symbols:
                        stats = candle_integration.get_storage_stats()
                        total_candles = sum(stats.values())
                        logger.info(f"Активные символы: {len(symbols)}, всего свечей: {total_candles}")
        else:
            logger.error("Не удалось запустить сбор данных")
            return 1
            
    except Exception as e:
        logger.error(f"Ошибка в работе системы: {e}")
        return 1
    finally:
        # Корректное завершение работы
        shutdown_system()
    
    logger.info("Работа системы завершена")
    return 0


if __name__ == "__main__":
    sys.exit(main())