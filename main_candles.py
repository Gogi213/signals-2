"""
Основной скрипт для запуска системы сбора trades и агрегации в свечи.

Интегрирует сбор данных с Binance и их агрегацию в 10-секундные OHLCV свечи.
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
        logging.FileHandler('candles_system.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class CandlesSystem:
    """Система сбора trades и агрегации в свечи."""
    
    def __init__(self):
        """Инициализация системы."""
        self.trade_collector = TradeCollector(min_volume_usd=100_000_000, save_to_file=True)
        self.candle_integration = CandleIntegration(
            interval_seconds=10,
            max_candles_per_symbol=1000,
            data_dir="data/candles",
            save_interval=60,
            auto_save=True
        )
        self.running = False
        
        # Добавляем callback для обработки trades
        self.trade_collector.add_trade_callback(self._process_trade)
        
        # Настройка обработчиков сигналов
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        logger.info("Система сбора свечей инициализирована")
    
    def _process_trade(self, trade):
        """
        Обработка входящего trade.
        
        Args:
            trade: Данные о сделке
        """
        try:
            # Добавляем trade в агрегатор свечей
            symbol = trade['symbol']
            price = trade['price']
            quantity = trade['quantity']
            timestamp = trade['time']
            
            success = self.candle_integration.add_trade(symbol, price, quantity, timestamp)
            if not success:
                logger.warning(f"Не удалось обработать trade для {symbol}")
        except Exception as e:
            logger.error(f"Ошибка при обработке trade: {e}")
    
    def _signal_handler(self, signum, frame):
        """Обработчик сигналов для корректного завершения."""
        logger.info(f"Получен сигнал {signum}, завершение работы...")
        self.stop()
    
    def start(self):
        """Запуск системы."""
        if self.running:
            logger.warning("Система уже запущена")
            return
        
        logger.info("Запуск системы сбора свечей...")
        
        # Инициализация компонентов свечей
        self.candle_integration.initialize()
        
        # Запуск сбора trades
        if not self.trade_collector.start_collection():
            logger.error("Не удалось запустить сбор trades")
            return
        
        self.running = True
        logger.info("Система сбора свечей запущена")
        
        # Ожидание сигнала завершения
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Получен сигнал прерывания")
        finally:
            self.stop()
    
    def stop(self):
        """Остановка системы."""
        if not self.running:
            return
        
        logger.info("Остановка системы сбора свечей...")
        
        self.running = False
        
        # Остановка сбора trades
        self.trade_collector.stop_collection()
        
        # Остановка и сохранение компонентов свечей
        self.candle_integration.shutdown()
        
        # Принудительное сохранение данных
        self.candle_integration.force_save()
        
        # Вывод статистики
        stats = self.candle_integration.get_storage_stats()
        logger.info(f"Статистика хранения свечей: {stats}")
        
        logger.info("Система сбора свечей остановлена")
    
    def get_status(self):
        """Получение статуса системы."""
        symbols = self.candle_integration.get_all_symbols()
        stats = self.candle_integration.get_storage_stats()
        
        return {
            'running': self.running,
            'symbols_count': len(symbols),
            'symbols': symbols,
            'storage_stats': stats
        }


def main():
    """Основная функция."""
    system = CandlesSystem()
    
    try:
        system.start()
    except Exception as e:
        logger.error(f"Ошибка в работе системы: {e}")
        system.stop()
        sys.exit(1)


if __name__ == "__main__":
    main()