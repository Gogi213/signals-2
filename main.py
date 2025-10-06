"""
HFT система: сбор trades и агрегация в 10-секундные свечи.

Минимальная архитектура (YAGNI + KISS):
- TradeCollector: WebSocket + фильтр по объему
- SimpleCandleAggregator: агрегация в свечи + автозакрытие

Архитектура: Binance → TradeCollector → SimpleCandleAggregator → SignalGenerator → print(signals)
"""

import logging
import signal
import sys
import time
from src.binance import TradeCollector, SimpleCandleAggregator, Candle, SignalGenerator, DataLogger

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

# Глобальные компоненты
collector = None
aggregator = None
signal_generator = None
data_logger = None


def signal_handler(sig, frame):
    """Обработчик сигнала для корректной остановки."""
    logger.info(f"Получен сигнал {sig}, завершение работы...")
    shutdown()
    sys.exit(0)


def shutdown():
    """Корректное завершение работы системы."""
    global collector, aggregator, signal_generator, data_logger

    if collector:
        collector.stop_collection()
        logger.info("Сборщик trades остановлен")

    if aggregator:
        aggregator.stop()
        logger.info("Агрегатор свечей остановлен")

    if signal_generator:
        logger.info("Генератор сигналов остановлен")

    if data_logger:
        logger.info("Логгер данных остановлен")


def on_candle_complete(candle: Candle):
    """
    Callback для обработки завершенных свечей.

    Args:
        candle: Завершенная свеча
    """
    from datetime import datetime

    # Проверка свечи на нули в OHLCV
    if data_logger:
        has_trouble = data_logger.check_and_log_trouble(candle)
        if has_trouble:
            logger.warning(f"{candle.symbol}: обнаружены нули в OHLCV!")

    # Преобразуем timestamp в читаемое время
    candle_time = datetime.fromtimestamp(candle.timestamp / 1000).strftime('%H:%M:%S')

    # Умное форматирование для цен (больше знаков для маленьких цен)
    if candle.close < 0.01:
        price_fmt = ".8f"
    elif candle.close < 1:
        price_fmt = ".6f"
    else:
        price_fmt = ".2f"

    # Выводим свечу
    print(f"{candle.symbol} | {candle_time} | "
          f"O:{candle.open:{price_fmt}} H:{candle.high:{price_fmt}} "
          f"L:{candle.low:{price_fmt}} C:{candle.close:{price_fmt}} | "
          f"V:{candle.volume:.4f} T:{candle.trades_count}")

    # Проверяем сигналы
    if signal_generator:
        signal = signal_generator.on_candle(candle)

        # Логируем результат проверки сигнала с деталями
        if data_logger:
            details = signal_generator.get_last_signal_details()
            data_logger.log_signal(candle, signal, details)

        if signal:
            print(f"  >>> SIGNAL: {signal}")


def main():
    """Основная функция."""
    global collector, aggregator, signal_generator, data_logger

    # Регистрация обработчика сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    logger.info("Запуск HFT системы")

    try:
        # Создание логгера данных
        data_logger = DataLogger()
        logger.info("Логгер данных запущен")

        # Создание генератора сигналов
        signal_generator = SignalGenerator(window_size=60)
        logger.info("Генератор сигналов запущен")

        # Создание агрегатора свечей (10с интервал)
        aggregator = SimpleCandleAggregator(
            interval_seconds=10,
            on_candle_complete=on_candle_complete
        )
        aggregator.start()
        logger.info("Агрегатор свечей запущен")

        # Черный список монет (крупные монеты с низкой волатильностью)
        BLACKLISTED_COINS = [
            'BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT',
            'LTCUSDT', 'ADAUSDT', 'DOGEUSDT', 'DOTUSDT', 'TRXUSDT'
        ]

        # Создание сборщика trades
        collector = TradeCollector(
            min_volume_usd=100_000_000,  # Фильтр по объему >100млн$
            blacklist=BLACKLISTED_COINS  # Исключаем монеты из черного списка
        )

        # Callback для передачи trades в агрегатор
        def trade_handler(trade):
            aggregator.add_trade(
                symbol=trade['symbol'],
                price=trade['price'],
                quantity=trade['quantity'],
                timestamp=trade['time']
            )

        collector.add_trade_callback(trade_handler)

        # Запуск сбора trades
        if collector.start_collection():
            logger.info(f"Сбор trades запущен для {collector.get_symbols_count()} инструментов")

            # Бесконечный цикл работы
            while collector.is_running:
                time.sleep(5)

                # Периодический вывод статистики
                if int(time.time()) % 60 == 0:
                    active_symbols = aggregator.get_active_symbols()
                    logger.info(f"Активных свечей: {len(active_symbols)}")
        else:
            logger.error("Не удалось запустить сбор trades")
            return 1

    except Exception as e:
        logger.error(f"Ошибка в работе системы: {e}")
        return 1
    finally:
        shutdown()

    logger.info("Работа системы завершена")
    return 0


if __name__ == "__main__":
    sys.exit(main())
