"""
Модуль для интеграции компонентов работы со свечами.

Реализует связывание компонентов сбора данных и агрегации в свечи.
"""

import logging
from typing import Optional
from .candle_aggregator import CandleAggregator
from .candle_saver import CandleSaver
from .candles import Candle

logger = logging.getLogger(__name__)


class CandleIntegration:
    """
    Интеграция компонентов работы со свечами.
    
    Связывает агрегатор свечей с сохранителем и обеспечивает
    целостность обработки данных.
    """
    
    def __init__(self, interval_seconds: int = 10, max_candles_per_symbol: int = 1000,
                 data_dir: str = "data/candles", save_interval: int = 60,
                 auto_save: bool = True):
        """
        Инициализация интеграции свечей.
        
        Args:
            interval_seconds: Интервал свечи в секундах
            max_candles_per_symbol: Максимальное количество свечей для каждого символа
            data_dir: Директория для сохранения файлов
            save_interval: Интервал сохранения в секундах
            auto_save: Включить автоматическое сохранение
        """
        # Создаем агрегатор свечей
        self.aggregator = CandleAggregator(
            interval_seconds=interval_seconds,
            max_candles_per_symbol=max_candles_per_symbol,
            on_candle_complete=self._on_candle_complete
        )
        
        # Создаем сохранитель свечей
        self.saver = CandleSaver(
            data_dir=data_dir,
            save_interval=save_interval
        )
        
        self.auto_save = auto_save
        self._initialized = False
        
        logger.info("CandleIntegration инициализирована")
    
    def _on_candle_complete(self, candle: Candle):
        """
        Callback функция для обработки завершенной свечи.
        
        Args:
            candle: Завершенная свеча
        """
        # Добавляем свечу в очередь на сохранение
        if self.auto_save:
            self.saver.add_candle(candle)
        
        # Преобразуем серверный таймстемп в читаемое время
        from datetime import datetime
        server_time = datetime.fromtimestamp(candle.timestamp / 1000).strftime('%H:%M:%S')
        
        # Получаем локальный таймстемп
        import time
        local_timestamp = int(time.time() * 1000)
        local_time = datetime.fromtimestamp(local_timestamp / 1000).strftime('%H:%M:%S')
        
        # Создаем свечу с обоими временами
        candle_data = {
            'symbol': candle.symbol,
            'server_time': server_time,  # Серверное время начала свечи
            'local_time': local_time,    # Локальное время завершения свечи
            'open': candle.open,
            'high': candle.high,
            'low': candle.low,
            'close': candle.close,
            'volume': candle.volume,
            'trades_count': candle.trades_count
        }
        
        # Выводим информацию о завершенной свече
        import json
        candle_str = json.dumps(candle_data, ensure_ascii=False)
        print(f"{candle.symbol}: {candle_str}")
    
    def initialize(self):
        """Инициализация компонентов."""
        if self._initialized:
            logger.warning("Компоненты уже инициализированы")
            return
        
        # Запускаем автоматическое закрытие свечей
        self.aggregator.start_auto_close()
        
        # Запускаем автоматическое сохранение, если включено
        if self.auto_save:
            self.saver.start_auto_save()
        
        self._initialized = True
        logger.info("Компоненты CandleIntegration инициализированы")
    
    def shutdown(self):
        """Завершение работы компонентов."""
        if not self._initialized:
            logger.warning("Компоненты не были инициализированы")
            return
        
        # Принудительно закрываем все активные свечи
        self.aggregator.force_close_all_candles()
        
        # Останавливаем автоматическое закрытие свечей
        self.aggregator.stop_auto_close()
        
        # Останавливаем автоматическое сохранение
        if self.auto_save:
            self.saver.stop_auto_save()
        
        self._initialized = False
        logger.info("Компоненты CandleIntegration остановлены")
    
    def add_trade(self, symbol: str, price: float, quantity: float, timestamp: int) -> bool:
        """
        Добавление trade в систему.
        
        Args:
            symbol: Торговая пара
            price: Цена сделки
            quantity: Количество в сделке
            timestamp: Время сделки в миллисекундах
            
        Returns:
            True, если trade обработан успешно, иначе False
        """
        if not self._initialized:
            logger.warning("Компоненты не инициализированы")
            return False
        
        return self.aggregator.add_trade(symbol, price, quantity, timestamp)
    
    def get_latest_candles(self, symbol: str, count: int = 1) -> list:
        """
        Получение последних свечей для символа.
        
        Args:
            symbol: Торговая пара
            count: Количество свечей для получения
            
        Returns:
            Список последних свечей
        """
        if not self._initialized:
            logger.warning("Компоненты не инициализированы")
            return []
        
        return self.aggregator.get_latest_candles(symbol, count)
    
    def get_latest_candle(self, symbol: str) -> Optional[Candle]:
        """
        Получение последней свечи для символа.
        
        Args:
            symbol: Торговая пара
            
        Returns:
            Последняя свеча или None, если нет свечей
        """
        if not self._initialized:
            logger.warning("Компоненты не инициализированы")
            return None
        
        return self.aggregator.get_latest_candle(symbol)
    
    def get_all_symbols(self) -> list:
        """
        Получение списка всех символов в системе.
        
        Returns:
            Список символов
        """
        if not self._initialized:
            logger.warning("Компоненты не инициализированы")
            return []
        
        return self.aggregator.get_all_symbols()
    
    def force_save(self) -> dict:
        """
        Принудительное сохранение всех ожидающих свечей.
        
        Returns:
            Словарь с количеством сохраненных свечей по символам
        """
        if not self._initialized:
            logger.warning("Компоненты не инициализированы")
            return {}
        
        return self.saver.force_save()
    
    def get_storage_stats(self) -> dict:
        """
        Получение статистики хранилища.
        
        Returns:
            Словарь со статистикой по символам
        """
        if not self._initialized:
            logger.warning("Компоненты не инициализированы")
            return {}
        
        return self.aggregator.get_storage_stats()
    
    def clear_all(self):
        """Очистка всех данных в системе."""
        if not self._initialized:
            logger.warning("Компоненты не инициализированы")
            return
        
        self.aggregator.clear_all()
        logger.info("Все данные в CandleIntegration очищены")