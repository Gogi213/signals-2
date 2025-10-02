"""
Тесты для модуля интеграции компонентов работы со свечами.

Проверяет корректность взаимодействия компонентов.
"""

import unittest
import tempfile
import os
import shutil
from src.binance.candle_integration import CandleIntegration
from src.binance.candles import Candle


class TestCandleIntegration(unittest.TestCase):
    """Тесты для класса CandleIntegration."""
    
    def setUp(self):
        """Настройка перед каждым тестом."""
        # Создаем временную директорию для тестов
        self.temp_dir = tempfile.mkdtemp()
        
        # Создаем интеграцию с временной директорией
        self.integration = CandleIntegration(
            interval_seconds=10,
            max_candles_per_symbol=100,
            data_dir=self.temp_dir,
            save_interval=60,
            auto_save=False  # Отключаем авто-сохранение для тестов
        )
        
        # Инициализируем компоненты
        self.integration.initialize()
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Завершаем работу компонентов
        self.integration.shutdown()
        
        # Удаляем временную директорию
        shutil.rmtree(self.temp_dir)
    
    def test_add_trade(self):
        """Тест добавления trade."""
        symbol = "BTCUSDT"
        price = 50000.0
        quantity = 1.5
        timestamp = 1000000000000
        
        # Добавляем trade
        result = self.integration.add_trade(symbol, price, quantity, timestamp)
        
        # Проверяем результат
        self.assertTrue(result)
        
        # Проверяем последнюю свечу
        latest_candle = self.integration.get_latest_candle(symbol)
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
        self.integration.add_trade(symbol, 50000.0, 1.0, 1000000000000)
        
        # Добавляем trade в следующем интервале (через 10 секунд)
        self.integration.add_trade(symbol, 50100.0, 0.5, 10000000001000)
        
        # Проверяем последнюю свечу
        latest_candle = self.integration.get_latest_candle(symbol)
        self.assertIsNotNone(latest_candle)
        self.assertEqual(latest_candle.open, 50100.0)
        self.assertEqual(latest_candle.close, 50100.0)
        self.assertEqual(latest_candle.volume, 0.5)
        
        # Проверяем последние свечи
        latest_candles = self.integration.get_latest_candles(symbol, 2)
        self.assertEqual(len(latest_candles), 2)
        self.assertEqual(latest_candles[0].open, 50000.0)
        self.assertEqual(latest_candles[1].open, 50100.0)
    
    def test_get_all_symbols(self):
        """Тест получения всех символов."""
        symbols = ["BTCUSDT", "ETHUSDT"]
        
        # Добавляем trades для разных символов
        self.integration.add_trade(symbols[0], 50000.0, 1.0, 1000000000000)
        self.integration.add_trade(symbols[1], 3000.0, 10.0, 1000000000000)
        
        # Получаем все символы
        all_symbols = self.integration.get_all_symbols()
        
        # Проверяем результат
        self.assertEqual(len(all_symbols), 2)
        self.assertIn(symbols[0], all_symbols)
        self.assertIn(symbols[1], all_symbols)
    
    def test_force_save(self):
        """Тест принудительного сохранения."""
        symbol = "BTCUSDT"
        
        # Добавляем trade
        self.integration.add_trade(symbol, 50000.0, 1.0, 1000000000000)
        
        # Принудительно сохраняем
        saved_counts = self.integration.force_save()
        
        # Проверяем результат
        self.assertEqual(len(saved_counts), 0)  # Нет завершенных свечей
        
        # Добавляем trade в следующем интервале
        self.integration.add_trade(symbol, 50100.0, 0.5, 10000000001000)
        
        # Принудительно сохраняем
        saved_counts = self.integration.force_save()
        
        # Проверяем результат
        self.assertEqual(len(saved_counts), 1)
        self.assertIn(symbol, saved_counts)
        self.assertEqual(saved_counts[symbol], 1)
    
    def test_get_storage_stats(self):
        """Тест получения статистики хранилища."""
        symbol = "BTCUSDT"
        
        # Добавляем trade
        self.integration.add_trade(symbol, 50000.0, 1.0, 1000000000000)
        
        # Получаем статистику
        stats = self.integration.get_storage_stats()
        
        # Проверяем результат
        self.assertEqual(len(stats), 0)  # Нет завершенных свечей
        
        # Добавляем trade в следующем интервале
        self.integration.add_trade(symbol, 50100.0, 0.5, 10000000001000)
        
        # Получаем статистику
        stats = self.integration.get_storage_stats()
        
        # Проверяем результат
        self.assertEqual(len(stats), 1)
        self.assertIn(symbol, stats)
        self.assertEqual(stats[symbol], 1)
    
    def test_clear_all(self):
        """Тест очистки всех данных."""
        # Добавляем trade
        self.integration.add_trade("BTCUSDT", 50000.0, 1.0, 1000000000000)
        
        # Очищаем все данные
        self.integration.clear_all()
        
        # Проверяем, что нет данных
        latest_candle = self.integration.get_latest_candle("BTCUSDT")
        self.assertIsNone(latest_candle)
        
        all_symbols = self.integration.get_all_symbols()
        self.assertEqual(len(all_symbols), 0)
    
    def test_auto_save(self):
        """Тест автоматического сохранения."""
        # Создаем интеграцию с включенным авто-сохранением
        auto_integration = CandleIntegration(
            interval_seconds=10,
            max_candles_per_symbol=100,
            data_dir=self.temp_dir,
            save_interval=1,  # Сохраняем каждую секунду
            auto_save=True
        )
        
        # Инициализируем компоненты
        auto_integration.initialize()
        
        try:
            symbol = "BTCUSDT"
            
            # Добавляем trade
            auto_integration.add_trade(symbol, 50000.0, 1.0, 1000000000000)
            
            # Добавляем trade в следующем интервале
            auto_integration.add_trade(symbol, 50100.0, 0.5, 10000000001000)
            
            # Ждем сохранения
            import time
            time.sleep(2)
            
            # Проверяем, что файл создан
            files = os.listdir(self.temp_dir)
            self.assertGreater(len(files), 0)
            
        finally:
            # Завершаем работу компонентов
            auto_integration.shutdown()


if __name__ == '__main__':
    unittest.main()