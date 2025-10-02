"""
Модуль для хранения завершенных свечей.

Реализует хранение свечей с использованием rolling window подхода.
"""

import logging
from collections import deque, defaultdict
from typing import Dict, List, Optional, Deque
from .candles import Candle

logger = logging.getLogger(__name__)


class CandleStorage:
    """
    Хранилище завершенных свечей с rolling window подходом.
    
    Хранит последние N свечей для каждого символа и предоставляет
    быстрый доступ к историческим данным.
    """
    
    def __init__(self, max_candles_per_symbol: int = 1000):
        """
        Инициализация хранилища свечей.
        
        Args:
            max_candles_per_symbol: Максимальное количество свечей для каждого символа
        """
        self.max_candles_per_symbol = max_candles_per_symbol
        self.candles: Dict[str, Deque[Candle]] = defaultdict(lambda: deque(maxlen=max_candles_per_symbol))
        logger.info(f"CandleStorage инициализирован с лимитом {max_candles_per_symbol} свечей на символ")
    
    def add_candle(self, candle: Candle):
        """
        Добавление свечи в хранилище.
        
        Args:
            candle: Свеча для добавления
        """
        self.candles[candle.symbol].append(candle)
        logger.debug(f"Добавлена свеча для {candle.symbol}: {candle.timestamp}")
    
    def get_latest_candles(self, symbol: str, count: int = 1) -> List[Candle]:
        """
        Получение последних свечей для символа.
        
        Args:
            symbol: Торговая пара
            count: Количество свечей для получения
            
        Returns:
            Список последних свечей
        """
        if symbol not in self.candles or not self.candles[symbol]:
            return []
        
        candle_list = list(self.candles[symbol])
        return candle_list[-count:] if count <= len(candle_list) else candle_list
    
    def get_candles_by_time_range(self, symbol: str, start_time: int, end_time: int) -> List[Candle]:
        """
        Получение свечей за временной диапазон.
        
        Args:
            symbol: Торговая пара
            start_time: Начальное время в миллисекундах
            end_time: Конечное время в миллисекундах
            
        Returns:
            Список свечей в указанном временном диапазоне
        """
        if symbol not in self.candles:
            return []
        
        return [
            candle for candle in self.candles[symbol]
            if start_time <= candle.timestamp <= end_time
        ]
    
    def get_latest_candle(self, symbol: str) -> Optional[Candle]:
        """
        Получение последней свечи для символа.
        
        Args:
            symbol: Торговая пара
            
        Returns:
            Последняя свеча или None, если нет свечей
        """
        latest_candles = self.get_latest_candles(symbol, 1)
        return latest_candles[0] if latest_candles else None
    
    def get_all_symbols(self) -> List[str]:
        """
        Получение списка всех символов в хранилище.
        
        Returns:
            Список символов
        """
        return list(self.candles.keys())
    
    def get_candle_count(self, symbol: str) -> int:
        """
        Получение количества свечей для символа.
        
        Args:
            symbol: Торговая пара
            
        Returns:
            Количество свечей
        """
        return len(self.candles[symbol])
    
    def clear_symbol(self, symbol: str):
        """
        Очистка свечей для символа.
        
        Args:
            symbol: Торговая пара
        """
        if symbol in self.candles:
            self.candles[symbol].clear()
            logger.info(f"Очищены свечи для символа {symbol}")
    
    def clear_all(self):
        """Очистка всех свечей."""
        self.candles.clear()
        logger.info("Очищены все свечи в хранилище")
    
    def get_storage_stats(self) -> Dict[str, int]:
        """
        Получение статистики хранилища.
        
        Returns:
            Словарь со статистикой по символам
        """
        return {symbol: len(candles) for symbol, candles in self.candles.items()}