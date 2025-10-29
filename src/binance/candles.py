"""
Модуль для работы с OHLCV свечами.

Реализует структуру данных для хранения свечей и базовые операции с ними.
"""

from dataclasses import dataclass
from typing import Dict, Any, Optional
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
    
    # Новые поля для направления и принтов
    direction: Optional[int] = None      # 1 = лонговое направление, 0 = шортовое
    long_prints: float = 0.0            # Объем лонговых принтов
    short_prints: float = 0.0           # Объем шортовых принтов
    HLdir: Optional[float] = None       # Индикатор направления (0-1)
    first_high_time: Optional[int] = None   # Время первого достижения high
    first_low_time: Optional[int] = None    # Время первого достижения low
    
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
            'trades_count': self.trades_count,
            'direction': self.direction,
            'long_prints': self.long_prints,
            'short_prints': self.short_prints,
            'HLdir': self.HLdir,
            'first_high_time': self.first_high_time,
            'first_low_time': self.first_low_time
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
            trades_count=data['trades_count'],
            direction=data.get('direction'),
            long_prints=data.get('long_prints', 0.0),
            short_prints=data.get('short_prints', 0.0),
            HLdir=data.get('HLdir'),
            first_high_time=data.get('first_high_time'),
            first_low_time=data.get('first_low_time')
        )
    
    @classmethod
    def from_json(cls, json_str: str) -> 'Candle':
        """Создание свечи из JSON строки."""
        data = json.loads(json_str)
        return cls.from_dict(data)


def get_candle_timestamp(timestamp_ms: int, interval_seconds: int = 1) -> int:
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
        trades_count=0,
        direction=None,
        long_prints=0.0,
        short_prints=0.0,
        first_high_time=None,
        first_low_time=None
    )