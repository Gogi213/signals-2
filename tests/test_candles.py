"""
Тесты для модуля работы со свечами.

Проверяет корректность создания и обновления свечей.
"""

import unittest
import time
from src.binance.candles import Candle, get_candle_timestamp, create_empty_candle


class TestCandles(unittest.TestCase):
    """Тесты для класса Candle и вспомогательных функций."""
    
    def test_candle_creation(self):
        """Тест создания свечи."""
        candle = Candle(
            symbol="BTCUSDT",
            timestamp=1000000000000,
            open=50000.0,
            high=51000.0,
            low=49000.0,
            close=50500.0,
            volume=100.5,
            trades_count=50
        )
        
        self.assertEqual(candle.symbol, "BTCUSDT")
        self.assertEqual(candle.timestamp, 1000000000000)
        self.assertEqual(candle.open, 50000.0)
        self.assertEqual(candle.high, 51000.0)
        self.assertEqual(candle.low, 49000.0)
        self.assertEqual(candle.close, 50500.0)
        self.assertEqual(candle.volume, 100.5)
        self.assertEqual(candle.trades_count, 50)
    
    def test_candle_to_dict(self):
        """Тест преобразования свечи в словарь."""
        candle = Candle(
            symbol="BTCUSDT",
            timestamp=1000000000000,
            open=50000.0,
            high=51000.0,
            low=49000.0,
            close=50500.0,
            volume=100.5,
            trades_count=50
        )
        
        candle_dict = candle.to_dict()
        
        self.assertEqual(candle_dict['symbol'], "BTCUSDT")
        self.assertEqual(candle_dict['timestamp'], 1000000000000)
        self.assertEqual(candle_dict['open'], 50000.0)
        self.assertEqual(candle_dict['high'], 51000.0)
        self.assertEqual(candle_dict['low'], 49000.0)
        self.assertEqual(candle_dict['close'], 50500.0)
        self.assertEqual(candle_dict['volume'], 100.5)
        self.assertEqual(candle_dict['trades_count'], 50)
    
    def test_candle_from_dict(self):
        """Тест создания свечи из словаря."""
        candle_dict = {
            'symbol': "BTCUSDT",
            'timestamp': 1000000000000,
            'open': 50000.0,
            'high': 51000.0,
            'low': 49000.0,
            'close': 50500.0,
            'volume': 100.5,
            'trades_count': 50
        }
        
        candle = Candle.from_dict(candle_dict)
        
        self.assertEqual(candle.symbol, "BTCUSDT")
        self.assertEqual(candle.timestamp, 1000000000000)
        self.assertEqual(candle.open, 50000.0)
        self.assertEqual(candle.high, 51000.0)
        self.assertEqual(candle.low, 49000.0)
        self.assertEqual(candle.close, 50500.0)
        self.assertEqual(candle.volume, 100.5)
        self.assertEqual(candle.trades_count, 50)
    
    def test_get_candle_timestamp(self):
        """Тест получения временной метки начала свечи."""
        # Тест с интервалом 10 секунд
        timestamp = 1000000000050  # 50 секунд внутри минуты
        candle_timestamp = get_candle_timestamp(timestamp, 10)
        self.assertEqual(candle_timestamp, 1000000000000)  # Начало 10-секундного интервала
        
        # Тест на границе интервала
        timestamp = 1000000000099  # 99 секунд внутри минуты
        candle_timestamp = get_candle_timestamp(timestamp, 10)
        self.assertEqual(candle_timestamp, 1000000000000)  # Начало 10-секундного интервала
        
        timestamp = 1000000000100  # 100 секунд (начало следующего интервала)
        candle_timestamp = get_candle_timestamp(timestamp, 10)
        self.assertEqual(candle_timestamp, 1000000000100)  # Начало следующего 10-секундного интервала
    
    def test_create_empty_candle(self):
        """Тест создания пустой свечи."""
        candle = create_empty_candle("BTCUSDT", 1000000000000)
        
        self.assertEqual(candle.symbol, "BTCUSDT")
        self.assertEqual(candle.timestamp, 1000000000000)
        self.assertEqual(candle.open, 0.0)
        self.assertEqual(candle.high, 0.0)
        self.assertEqual(candle.low, 0.0)
        self.assertEqual(candle.close, 0.0)
        self.assertEqual(candle.volume, 0.0)
        self.assertEqual(candle.trades_count, 0)


if __name__ == '__main__':
    unittest.main()