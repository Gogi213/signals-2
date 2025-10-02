"""
Модуль для агрегации trades в свечи.

Реализует основной класс для агрегации trades данных в 10-секундные OHLCV свечи.
"""

import logging
import threading
import time
from typing import Dict, Callable, Optional
from .candles import Candle
from .candle_buffer import CandleBuffer
from .candle_storage import CandleStorage

logger = logging.getLogger(__name__)


class CandleAggregator:
    """
    Основной класс агрегации свечей.
    
    Управляет буфером для активных свечей, обрабатывает закрытие временных окон
    и передает завершенные свечи в хранилище.
    """
    
    def __init__(self, interval_seconds: int = 10, max_candles_per_symbol: int = 1000,
                 on_candle_complete: Optional[Callable[[Candle], None]] = None):
        """
        Инициализация агрегатора свечей.
        
        Args:
            interval_seconds: Интервал свечи в секундах
            max_candles_per_symbol: Максимальное количество свечей для каждого символа
            on_candle_complete: Callback функция, вызываемая при завершении свечи
        """
        self.interval_seconds = interval_seconds
        self.buffer = CandleBuffer(interval_seconds)
        self.storage = CandleStorage(max_candles_per_symbol)
        self.on_candle_complete = on_candle_complete
        self._running = False
        self._lock = threading.Lock()
        
        logger.info(f"CandleAggregator инициализирован с интервалом {interval_seconds} секунд")
    
    def add_trade(self, symbol: str, price: float, quantity: float, timestamp: int) -> bool:
        """
        Добавление trade в агрегатор.
        
        Args:
            symbol: Торговая пара
            price: Цена сделки
            quantity: Количество в сделке
            timestamp: Время сделки в миллисекундах
            
        Returns:
            True, если trade обработан успешно, иначе False
        """
        try:
            with self._lock:
                completed_candle = self.buffer.add_trade(symbol, price, quantity, timestamp)
                
                if completed_candle:
                    self.storage.add_candle(completed_candle)
                    logger.debug(f"Добавлена завершенная свеча в хранилище: {completed_candle.symbol}")
                    
                    # Вызываем callback функцию, если она установлена
                    if self.on_candle_complete:
                        self.on_candle_complete(completed_candle)
                
                return True
        except Exception as e:
            logger.error(f"Ошибка при обработке trade для {symbol}: {e}")
            return False
    
    def get_latest_candles(self, symbol: str, count: int = 1) -> list:
        """
        Получение последних свечей для символа.
        
        Args:
            symbol: Торговая пара
            count: Количество свечей для получения
            
        Returns:
            Список последних свечей
        """
        with self._lock:
            return self.storage.get_latest_candles(symbol, count)
    
    def get_latest_candle(self, symbol: str) -> Optional[Candle]:
        """
        Получение последней свечи для символа.
        
        Args:
            symbol: Торговая пара
            
        Returns:
            Последняя свеча или None, если нет свечей
        """
        with self._lock:
            # Сначала проверяем активную свечу
            active_candle = self.buffer.get_active_candle(symbol)
            if active_candle:
                return active_candle
            
            # Если нет активной свечи, возвращаем последнюю из хранилища
            return self.storage.get_latest_candle(symbol)
    
    def get_candles_by_time_range(self, symbol: str, start_time: int, end_time: int) -> list:
        """
        Получение свечей за временной диапазон.
        
        Args:
            symbol: Торговая пара
            start_time: Начальное время в миллисекундах
            end_time: Конечное время в миллисекундах
            
        Returns:
            Список свечей в указанном временном диапазоне
        """
        with self._lock:
            return self.storage.get_candles_by_time_range(symbol, start_time, end_time)
    
    def get_all_symbols(self) -> list:
        """
        Получение списка всех символов в агрегаторе.
        
        Returns:
            Список символов
        """
        with self._lock:
            symbols = set(self.storage.get_all_symbols())
            symbols.update(self.buffer.active_candles.keys())
            return list(symbols)
    
    def force_close_all_candles(self) -> Dict[str, Candle]:
        """
        Принудительное закрытие всех активных свечей.
        
        Returns:
            Словарь с закрытыми свечами по символам
        """
        with self._lock:
            closed_candles = self.buffer.force_close_candles()
            
            for candle in closed_candles.values():
                self.storage.add_candle(candle)
                
                # Вызываем callback функцию, если она установлена
                if self.on_candle_complete:
                    self.on_candle_complete(candle)
            
            return closed_candles
    
    def get_storage_stats(self) -> Dict[str, int]:
        """
        Получение статистики хранилища.
        
        Returns:
            Словарь со статистикой по символам
        """
        with self._lock:
            return self.storage.get_storage_stats()
    
    def clear_all(self):
        """Очистка всех данных в агрегаторе."""
        with self._lock:
            self.buffer.clear()
            self.storage.clear_all()
            logger.info("Все данные в агрегаторе очищены")
    
    def start_auto_close(self, check_interval: float = 1.0):
        """
        Запуск автоматического закрытия свечей по таймеру.
        
        Args:
            check_interval: Интервал проверки в секундах
        """
        if self._running:
            logger.warning("Автоматическое закрытие уже запущено")
            return
        
        self._running = True
        
        def auto_close_worker():
            while self._running:
                try:
                    # Проверяем все активные свечи и закрываем те, у которых истекло время
                    current_time = int(time.time() * 1000)
                    symbols_to_check = list(self.buffer.active_candles.keys())
                    
                    for symbol in symbols_to_check:
                        active_candle = self.buffer.get_active_candle(symbol)
                        if active_candle:
                            candle_end_time = active_candle.timestamp + (self.interval_seconds * 1000)
                            if current_time >= candle_end_time:
                                # Время свечи истекло, закрываем ее
                                completed_candle = self.buffer.add_trade(
                                    symbol, 
                                    active_candle.close, 
                                    0.0, 
                                    candle_end_time
                                )
                                
                                if completed_candle:
                                    self.storage.add_candle(completed_candle)
                                    logger.debug(f"Автоматически закрыта свеча для {symbol}")
                                    
                                    # Вызываем callback функцию, если она установлена
                                    if self.on_candle_complete:
                                        self.on_candle_complete(completed_candle)
                    
                    time.sleep(check_interval)
                except Exception as e:
                    logger.error(f"Ошибка в автоматическом закрытии свечей: {e}")
                    time.sleep(check_interval)
        
        self._auto_close_thread = threading.Thread(target=auto_close_worker, daemon=True)
        self._auto_close_thread.start()
        logger.info(f"Запущено автоматическое закрытие свечей с интервалом {check_interval} секунд")
    
    def stop_auto_close(self):
        """Остановка автоматического закрытия свечей."""
        self._running = False
        if hasattr(self, '_auto_close_thread') and self._auto_close_thread.is_alive():
            self._auto_close_thread.join(timeout=2.0)
        logger.info("Автоматическое закрытие свечей остановлено")