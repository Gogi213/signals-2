"""
Тесты для модуля агрегации свечей.

Проверяет корректность работы агрегатора и интеграцию компонентов.
"""

import unittest
import time
from src.binance.candle_aggregator import CandleAggregator
from src.binance.candles import Candle


class TestCandleAggregator(unittest.TestCase):
    """Тесты для класса CandleAggregator."""
    
    def setUp(self):
        """Настройка перед каждым тестом."""
        self.completed_candles = []
        self.aggregator = CandleAggregator(
            interval_seconds=10,
            max_candles_per_symbol=100,
            on_candle_complete=self._on_candle_complete
        )
    
    def _on_candle_complete(self, candle: Candle):
        """Callback для обработки завершенных свечей."""
        self.completed_candles.append(candle)
    
    def test_add_trade(self):
        """Тест добавления trade."""
        symbol = "BTCUSDT"
        price = 50000.0
        quantity = 1.5
        timestamp = 1000000000000
        
        # Добавляем trade
        result = self.aggregator.add_trade(symbol, price, quantity, timestamp)
        
        # Проверяем результат
        self.assertTrue(result)
        
        # Проверяем, что нет завершенных свечей
        self.assertEqual(len(self.completed_candles), 0)
        
        # Проверяем последнюю свечу
        latest_candle = self.aggregator.get_latest_candle(symbol)
        self.assertIsNotNone(latest_candle)
        self.assertEqual(latest_candle.symbol, symbol)
        self.assertEqual(latest_candle.open, price)
        self.assertEqual(latest_candle.close, price)
        self.assertEqual(latest_candle.volume, quantity)
        self.assertEqual(latest_candle.trades_count, 1)
    
    def test_add_trade_multiple_intervals(self):
        """Тест добавления trades в разные временные интервалы."""
        symbol = "BTCUSDT"
        
        # Добавляем trade в первом интервале
        self.aggregator.add_trade(symbol, 50000.0, 1.0, 1000000000000)
        
        # Добавляем trade в следующем интервале (через 10 секунд)
        self.aggregator.add_trade(symbol, 50100.0, 0.5, 10000000001000)
        
        # Проверяем, что есть одна завершенная свеча
        self.assertEqual(len(self.completed_candles), 1)
        self.assertEqual(self.completed_candles[0].symbol, symbol)
        self.assertEqual(self.completed_candles[0].open, 50000.0)
        self.assertEqual(self.completed_candles[0].close, 50000.0)
        self.assertEqual(self.completed_candles[0].volume, 1.0)
        
        # Проверяем последнюю свечу
        latest_candle = self.aggregator.get_latest_candle(symbol)
        self.assertIsNotNone(latest_candle)
        self.assertEqual(latest_candle.open, 50100.0)
        self.assertEqual(latest_candle.close, 50100.0)
        self.assertEqual(latest_candle.volume, 0.5)
    
    def test_get_latest_candles(self):
        """Тест получения последних свечей."""
        symbol = "BTCUSDT"
        
        # Добавляем несколько trades в разных интервалах
        self.aggregator.add_trade(symbol, 50000.0, 1.0, 1000000000000)
        self.aggregator.add_trade(symbol, 50100.0, 0.5, 10000000001000)
        self.aggregator.add_trade(symbol, 50200.0, 0.3, 10000000002000)
        
        # Получаем последние 2 свечи
        latest_candles = self.aggregator.get_latest_candles(symbol, 2)
        
        # Проверяем результат
        self.assertEqual(len(latest_candles), 2)
        self.assertEqual(latest_candles[0].open, 50100.0)
        self.assertEqual(latest_candles[1].open, 50200.0)
    
    def test_get_all_symbols(self):
        """Тест получения всех символов."""
        symbols = ["BTCUSDT", "ETHUSDT"]
        
        # Добавляем trades для разных символов
        self.aggregator.add_trade(symbols[0], 50000.0, 1.0, 1000000000000)
        self.aggregator.add_trade(symbols[1], 3000.0, 10.0, 1000000000000)
        
        # Получаем все символы
        all_symbols = self.aggregator.get_all_symbols()
        
        # Проверяем результат
        self.assertEqual(len(all_symbols), 2)
        self.assertIn(symbols[0], all_symbols)
        self.assertIn(symbols[1], all_symbols)
    
    def test_force_close_all_candles(self):
        """Тест принудительного закрытия всех свечей."""
        symbols = ["BTCUSDT", "ETHUSDT"]
        
        # Добавляем trades для разных символов
        self.aggregator.add_trade(symbols[0], 50000.0, 1.0, 1000000000000)
        self.aggregator.add_trade(symbols[1], 3000.0, 10.0, 1000000000000)
        
        # Принудительно закрываем все свечи
        closed_candles = self.aggregator.force_close_all_candles()
        
        # Проверяем результат
        self.assertEqual(len(closed_candles), 2)
        self.assertIn(symbols[0], closed_candles)
        self.assertIn(symbols[1], closed_candles)
        
        # Проверяем, что есть 2 завершенные свечи
        self.assertEqual(len(self.completed_candles), 2)
    
    def test_get_storage_stats(self):
        """Тест получения статистики хранилища."""
        symbols = ["BTCUSDT", "ETHUSDT"]
        
        # Добавляем trades для разных символов
        self.aggregator.add_trade(symbols[0], 50000.0, 1.0, 1000000000000)
        self.aggregator.add_trade(symbols[1], 3000.0, 10.0, 1000000000000)
        
        # Получаем статистику
        stats = self.aggregator.get_storage_stats()
        
        # Проверяем результат
        self.assertEqual(len(stats), 0)  # Нет завершенных свечей
        
        # Принудительно закрываем свечи
        self.aggregator.force_close_all_candles()
        
        # Получаем статистику снова
        stats = self.aggregator.get_storage_stats()
        
        # Проверяем результат
        self.assertEqual(len(stats), 2)
        self.assertIn(symbols[0], stats)
        self.assertIn(symbols[1], stats)
        self.assertEqual(stats[symbols[0]], 1)
        self.assertEqual(stats[symbols[1]], 1)
    
    def test_clear_all(self):
        """Тест очистки всех данных."""
        # Добавляем trade
        self.aggregator.add_trade("BTCUSDT", 50000.0, 1.0, 1000000000000)
        
        # Очищаем все данные
        self.aggregator.clear_all()
        
        # Проверяем, что нет данных
        latest_candle = self.aggregator.get_latest_candle("BTCUSDT")
        self.assertIsNone(latest_candle)
        
        all_symbols = self.aggregator.get_all_symbols()
        self.assertEqual(len(all_symbols), 0)


if __name__ == '__main__':
    unittest.main()