"""
Тесты для модуля сбора trades.
"""

import unittest
import json
import tempfile
import os
from unittest.mock import Mock, patch, MagicMock
from src.binance.collector import TradeCollector


class TestTradeCollector(unittest.TestCase):
    """Тесты для класса TradeCollector."""
    
    def setUp(self):
        """Подготовка тестовых данных."""
        # Создание временной директории для данных
        self.temp_dir = tempfile.mkdtemp()
        
        # Мок для клиента
        self.mock_client = Mock()
        self.mock_client.get_24hr_ticker.return_value = [
            {
                'symbol': 'BTCUSDT',
                'quoteVolume': '150000000',
                'priceChangePercent': '2.5',
                'lastPrice': '45000.00'
            },
            {
                'symbol': 'ETHUSDT',
                'quoteVolume': '80000000',
                'priceChangePercent': '1.2',
                'lastPrice': '3000.00'
            }
        ]
    
    def tearDown(self):
        """Очистка после тестов."""
        # Удаление временной директории
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    @patch('src.binance.collector.BinanceWebSocketClient')
    def test_initialization(self, mock_client_class):
        """Тест инициализации сборщика."""
        mock_client_class.return_value = self.mock_client
        
        collector = TradeCollector(min_volume_usd=100_000_000, save_to_file=False)
        
        self.assertEqual(collector.min_volume_usd, 100_000_000)
        self.assertFalse(collector.save_to_file)
        self.assertFalse(collector.is_running)
        self.assertEqual(len(collector.collected_trades), 0)
        self.assertEqual(len(collector.symbols), 0)
    
    @patch('src.binance.collector.BinanceWebSocketClient')
    def test_initialize_symbols(self, mock_client_class):
        """Тест инициализации символов."""
        mock_client_class.return_value = self.mock_client
        
        collector = TradeCollector(save_to_file=False)
        
        # Инициализация символов
        result = collector.initialize_symbols()
        
        self.assertTrue(result)
        self.assertEqual(len(collector.symbols), 1)  # Только BTCUSDT проходит фильтр
        self.assertIn('BTCUSDT', collector.symbols)
        self.assertNotIn('ETHUSDT', collector.symbols)
    
    @patch('src.binance.collector.BinanceWebSocketClient')
    def test_initialize_symbols_no_data(self, mock_client_class):
        """Тест инициализации символов при отсутствии данных."""
        self.mock_client.get_24hr_ticker.return_value = None
        mock_client_class.return_value = self.mock_client
        
        collector = TradeCollector(save_to_file=False)
        
        # Инициализация символов
        result = collector.initialize_symbols()
        
        self.assertFalse(result)
        self.assertEqual(len(collector.symbols), 0)
    
    @patch('src.binance.collector.BinanceWebSocketClient')
    def test_handle_trade(self, mock_client_class):
        """Тест обработки trade."""
        mock_client_class.return_value = self.mock_client
        
        collector = TradeCollector(save_to_file=False)
        
        # Тестовые данные trade
        trade_data = {
            'data': {
                's': 'BTCUSDT',
                'p': '45000.00',
                'q': '0.1',
                'T': 1234567890,
                'm': False
            }
        }
        
        # Обработка trade
        collector._handle_trade(trade_data)
        
        # Проверка результатов
        self.assertEqual(len(collector.collected_trades), 1)
        trade = collector.collected_trades[0]
        self.assertEqual(trade['symbol'], 'BTCUSDT')
        self.assertEqual(trade['price'], 45000.0)
        self.assertEqual(trade['quantity'], 0.1)
        self.assertEqual(trade['time'], 1234567890)
        self.assertFalse(trade['is_buyer_maker'])
    
    @patch('src.binance.collector.BinanceWebSocketClient')
    def test_trade_callback(self, mock_client_class):
        """Тест вызова callback для trade."""
        mock_client_class.return_value = self.mock_client
        
        collector = TradeCollector(save_to_file=False)
        
        # Мок для callback
        callback_mock = Mock()
        collector.add_trade_callback(callback_mock)
        
        # Тестовые данные trade
        trade_data = {
            'data': {
                's': 'BTCUSDT',
                'p': '45000.00',
                'q': '0.1',
                'T': 1234567890,
                'm': False
            }
        }
        
        # Обработка trade
        collector._handle_trade(trade_data)
        
        # Проверка вызова callback
        callback_mock.assert_called_once()
        args = callback_mock.call_args[0][0]
        self.assertEqual(args['symbol'], 'BTCUSDT')
        self.assertEqual(args['price'], 45000.0)
    
    @patch('src.binance.collector.BinanceWebSocketClient')
    @patch('builtins.open')
    @patch('json.dump')
    def test_save_trades_to_file(self, mock_json_dump, mock_open, mock_client_class):
        """Тест сохранения trades в файл."""
        mock_client_class.return_value = self.mock_client
        
        # Мок для файловой системы
        mock_file = Mock()
        mock_open.return_value.__enter__.return_value = mock_file
        
        collector = TradeCollector(save_to_file=True)
        
        # Добавление тестовых trades
        collector.collected_trades = [
            {
                'symbol': 'BTCUSDT',
                'price': 45000.0,
                'quantity': 0.1,
                'time': 1234567890,
                'is_buyer_maker': False
            }
        ]
        
        # Сохранение в файл
        collector._save_trades_to_file()
        
        # Проверка вызова open и json.dump
        mock_open.assert_called_once()
        mock_json_dump.assert_called_once()
        
        # Проверка очистки коллекции
        self.assertEqual(len(collector.collected_trades), 0)


if __name__ == '__main__':
    unittest.main()