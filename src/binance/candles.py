"""
Модуль для работы с OHLCV свечами.

Реализует структуру данных для хранения свечей и базовые операции с ними.
"""

from dataclasses import dataclass
from typing import Dict, Any
import time
import json


@dataclass
class Candle:
    """Структура данных для OHLCV свечи."""
    symbol: str      # Торговая пара
    timestamp: int   # Время начала свечи (UTC)
    open: float      # Цена открытия
    high: float      # Максимальная цена
    low: float       # Минимальная цена
    close: float     # Цена закрытия
    volume: float    # Объем торгов
    trades_count: int # Количество сделок
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразование свечи в словарь."""
        return {
            'symbol': self.symbol,
            'timestamp': self.timestamp,
            'open': self.open,
            'high': self.high,
            'low': self.low,
            'close': self.close,
            'volume': self.volume,
            'trades_count': self.trades_count
        }
    
    def to_json(self) -> str:
        """Преобразование свечи в JSON строку без округления."""
        # Используем представление чисел с полной точностью
        data = self.to_dict()
        return json.dumps(data, ensure_ascii=False)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Candle':
        """Создание свечи из словаря."""
        return cls(
            symbol=data['symbol'],
            timestamp=data['timestamp'],
            open=data['open'],
            high=data['high'],
            low=data['low'],
            close=data['close'],
            volume=data['volume'],
            trades_count=data['trades_count']
        )
    
    @classmethod
    def from_json(cls, json_str: str) -> 'Candle':
        """Создание свечи из JSON строки."""
        data = json.loads(json_str)
        return cls.from_dict(data)


def get_candle_timestamp(timestamp_ms: int, interval_seconds: int = 10) -> int:
    """
    Получение временной метки начала свечи.
    
    Args:
        timestamp_ms: Временная метка в миллисекундах
        interval_seconds: Интервал свечи в секундах
        
    Returns:
        Временная метка начала свечи в миллисекундах
    """
    timestamp_s = timestamp_ms // 1000
    candle_start_s = (timestamp_s // interval_seconds) * interval_seconds
    return candle_start_s * 1000


def create_empty_candle(symbol: str, timestamp: int) -> Candle:
    """
    Создание пустой свечи.
    
    Args:
        symbol: Торговая пара
        timestamp: Временная метка начала свечи
        
    Returns:
        Пустая свеча с нулевыми значениями
    """
    return Candle(
        symbol=symbol,
        timestamp=timestamp,
        open=0.0,
        high=0.0,
        low=0.0,
        close=0.0,
        volume=0.0,
        trades_count=0
    )