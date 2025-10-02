"""
Тесты для модуля буферизации свечей.

Проверяет корректность обновления активных свечей и их закрытия.
"""

import unittest
import time
from src.binance.candle_buffer import CandleBuffer
from src.binance.candles import Candle


class TestCandleBuffer(unittest.TestCase):
    """Тесты для класса CandleBuffer."""
    
    def setUp(self):
        """Настройка перед каждым тестом."""
        self.buffer = CandleBuffer(interval_seconds=10)
    
    def test_add_trade_new_candle(self):
        """Тест добавления trade и создания новой свечи."""
        symbol = "BTCUSDT"
        price = 50000.0
        quantity = 1.5
        timestamp = 1000000000000  # Кратное 10 секундам
        
        # Добавляем trade
        completed_candle = self.buffer.add_trade(symbol, price, quantity, timestamp)
        
        # Не должно быть завершенной свечи
        self.assertIsNone(completed_candle)
        
        # Проверяем активную свечу
        active_candle = self.buffer.get_active_candle(symbol)
        self.assertIsNotNone(active_candle)
        self.assertEqual(active_candle.symbol, symbol)
        self.assertEqual(active_candle.open, price)
        self.assertEqual(active_candle.high, price)
        self.assertEqual(active_candle.low, price)
        self.assertEqual(active_candle.close, price)
        self.assertEqual(active_candle.volume, quantity)
        self.assertEqual(active_candle.trades_count, 1)
    
    def test_add_trade_update_candle(self):
        """Тест добавления trade и обновления существующей свечи."""
        symbol = "BTCUSDT"
        
        # Добавляем первый trade
        self.buffer.add_trade(symbol, 50000.0, 1.0, 1000000000000)
        
        # Добавляем второй trade с более высокой ценой
        completed_candle = self.buffer.add_trade(symbol, 50100.0, 0.5, 1000000000005)
        
        # Не должно быть завершенной свечи
        self.assertIsNone(completed_candle)
        
        # Проверяем активную свечу
        active_candle = self.buffer.get_active_candle(symbol)
        self.assertIsNotNone(active_candle)
        self.assertEqual(active_candle.open, 50000.0)
        self.assertEqual(active_candle.high, 50100.0)
        self.assertEqual(active_candle.low, 50000.0)
        self.assertEqual(active_candle.close, 50100.0)
        self.assertEqual(active_candle.volume, 1.5)
        self.assertEqual(active_candle.trades_count, 2)
    
    def test_add_trade_new_interval(self):
        """Тест добавления trade в новый временной интервал."""
        symbol = "BTCUSDT"
        
        # Добавляем trade в первом интервале
        self.buffer.add_trade(symbol, 50000.0, 1.0, 1000000000000)
        
        # Добавляем trade в следующем интервале (через 10 секунд)
        completed_candle = self.buffer.add_trade(symbol, 50100.0, 0.5, 10000000001000)
        
        # Должна быть завершенная свеча
        self.assertIsNotNone(completed_candle)
        self.assertEqual(completed_candle.symbol, symbol)
        self.assertEqual(completed_candle.open, 50000.0)
        self.assertEqual(completed_candle.close, 50000.0)
        self.assertEqual(completed_candle.volume, 1.0)
        self.assertEqual(completed_candle.trades_count, 1)
        
        # Проверяем новую активную свечу
        active_candle = self.buffer.get_active_candle(symbol)
        self.assertIsNotNone(active_candle)
        self.assertEqual(active_candle.open, 50100.0)
        self.assertEqual(active_candle.close, 50100.0)
        self.assertEqual(active_candle.volume, 0.5)
        self.assertEqual(active_candle.trades_count, 1)
    
    def test_force_close_candles(self):
        """Тест принудительного закрытия всех свечей."""
        symbols = ["BTCUSDT", "ETHUSDT"]
        
        # Добавляем trades для разных символов
        self.buffer.add_trade(symbols[0], 50000.0, 1.0, 1000000000000)
        self.buffer.add_trade(symbols[1], 3000.0, 10.0, 1000000000000)
        
        # Принудительно закрываем свечи
        closed_candles = self.buffer.force_close_candles()
        
        # Проверяем количество закрытых свечей
        self.assertEqual(len(closed_candles), 2)
        self.assertIn(symbols[0], closed_candles)
        self.assertIn(symbols[1], closed_candles)
        
        # Проверяем, что нет активных свечей
        for symbol in symbols:
            active_candle = self.buffer.get_active_candle(symbol)
            self.assertIsNone(active_candle)
    
    def test_clear(self):
        """Тест очистки буфера."""
        # Добавляем trade
        self.buffer.add_trade("BTCUSDT", 50000.0, 1.0, 1000000000000)
        
        # Очищаем буфер
        self.buffer.clear()
        
        # Проверяем, что нет активных свечей
        active_candle = self.buffer.get_active_candle("BTCUSDT")
        self.assertIsNone(active_candle)


if __name__ == '__main__':
    unittest.main()