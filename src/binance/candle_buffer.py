"""
Модуль для буферизации активных свечей.

Реализует буфер для хранения и обновления текущих формирующихся свечей.
"""

import logging
from typing import Dict, Optional
from .candles import Candle, get_candle_timestamp, create_empty_candle

logger = logging.getLogger(__name__)


class CandleBuffer:
    """
    Буфер для активных свечей.
    
    Хранит текущие формирующиеся свечи по символам и обновляет их
    при поступлении новых trades.
    """
    
    def __init__(self, interval_seconds: int = 10):
        """
        Инициализация буфера свечей.
        
        Args:
            interval_seconds: Интервал свечи в секундах
        """
        self.interval_seconds = interval_seconds
        self.active_candles: Dict[str, Candle] = {}
        logger.info(f"CandleBuffer инициализирован с интервалом {interval_seconds} секунд")
    
    def add_trade(self, symbol: str, price: float, quantity: float, timestamp: int) -> Optional[Candle]:
        """
        Добавление trade в буфер и обновление соответствующей свечи.
        
        Args:
            symbol: Торговая пара
            price: Цена сделки
            quantity: Количество в сделке
            timestamp: Время сделки в миллисекундах
            
        Returns:
            Завершенная свеча, если trade закрыл временное окно, иначе None
        """
        # Определяем временную метку начала свечи
        candle_timestamp = get_candle_timestamp(timestamp, self.interval_seconds)
        
        # Проверяем, есть ли уже активная свеча для этого символа и времени
        candle_key = f"{symbol}_{candle_timestamp}"
        
        # Если это новая свеча, проверяем, нужно ли закрыть предыдущую
        completed_candle = None
        if symbol in self.active_candles:
            current_candle = self.active_candles[symbol]
            if current_candle.timestamp != candle_timestamp:
                # Время свечи изменилось, закрываем предыдущую
                completed_candle = current_candle
                logger.debug(f"Завершена свеча для {symbol}: {completed_candle.to_dict()}")
        
        # Создаем или получаем активную свечу
        if candle_key not in [f"{s}_{c.timestamp}" for s, c in self.active_candles.items() if s == symbol]:
            # Создаем новую свечу
            self.active_candles[symbol] = create_empty_candle(symbol, candle_timestamp)
            active_candle = self.active_candles[symbol]
            active_candle.open = price
            active_candle.high = price
            active_candle.low = price
            active_candle.close = price
            logger.debug(f"Создана новая свеча для {symbol} в {candle_timestamp}")
        else:
            # Обновляем существующую свечу
            active_candle = self.active_candles[symbol]
        
        # Обновляем значения свечи
        active_candle.high = max(active_candle.high, price)
        active_candle.low = min(active_candle.low, price)
        active_candle.close = price
        active_candle.volume += quantity
        active_candle.trades_count += 1
        
        return completed_candle
    
    def get_active_candle(self, symbol: str) -> Optional[Candle]:
        """
        Получение активной свечи для символа.
        
        Args:
            symbol: Торговая пара
            
        Returns:
            Активная свеча или None, если нет активной свечи
        """
        return self.active_candles.get(symbol)
    
    def force_close_candles(self) -> Dict[str, Candle]:
        """
        Принудительное закрытие всех активных свечей.
        
        Returns:
            Словарь с закрытыми свечами по символам
        """
        closed_candles = self.active_candles.copy()
        self.active_candles.clear()
        logger.info(f"Принудительно закрыто {len(closed_candles)} свечей")
        return closed_candles
    
    def clear(self):
        """Очистка буфера."""
        self.active_candles.clear()
        logger.info("Буфер свечей очищен")