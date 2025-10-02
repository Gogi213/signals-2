"""
Тесты для модуля фильтрации инструментов.
"""

import unittest
from src.binance.filters import VolumeFilter


class TestVolumeFilter(unittest.TestCase):
    """Тесты для класса VolumeFilter."""
    
    def setUp(self):
        """Подготовка тестовых данных."""
        self.filter = VolumeFilter(min_volume_usd=100_000_000)
        
        # Тестовые данные
        self.test_ticker_data = [
            {
                'symbol': 'BTCUSDT',
                'quoteVolume': '150000000',  # 150M USD
                'priceChangePercent': '2.5',
                'lastPrice': '45000.00'
            },
            {
                'symbol': 'ETHUSDT',
                'quoteVolume': '80000000',   # 80M USD (ниже порога)
                'priceChangePercent': '1.2',
                'lastPrice': '3000.00'
            },
            {
                'symbol': 'ADAUSDT',
                'quoteVolume': '120000000',  # 120M USD
                'priceChangePercent': '-0.5',
                'lastPrice': '1.2'
            },
            {
                'symbol': 'DOGEUSDT',
                'quoteVolume': '50000000',   # 50M USD (ниже порога)
                'priceChangePercent': '3.1',
                'lastPrice': '0.2'
            }
        ]
    
    def test_filter_by_volume(self):
        """Тест фильтрации по объему."""
        result = self.filter.filter_by_volume(self.test_ticker_data)
        
        # Должны остаться только BTCUSDT и ADAUSDT
        self.assertEqual(len(result), 2)
        
        symbols = [item['symbol'] for item in result]
        self.assertIn('BTCUSDT', symbols)
        self.assertIn('ADAUSDT', symbols)
        self.assertNotIn('ETHUSDT', symbols)
        self.assertNotIn('DOGEUSDT', symbols)
        
        # Проверка корректности данных
        btc_data = next(item for item in result if item['symbol'] == 'BTCUSDT')
        self.assertEqual(btc_data['volume_usd'], 150000000.0)
        self.assertEqual(btc_data['price_change'], 2.5)
        self.assertEqual(btc_data['last_price'], 45000.0)
    
    def test_get_top_volume_symbols(self):
        """Тест получения топ символов по объему."""
        result = self.filter.get_top_volume_symbols(self.test_ticker_data, limit=1)
        
        # Должен быть только BTCUSDT (наибольший объем)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['symbol'], 'BTCUSDT')
    
    def test_extract_symbol_names(self):
        """Тест извлечения названий символов."""
        filtered = self.filter.filter_by_volume(self.test_ticker_data)
        symbols = self.filter.extract_symbol_names(filtered)
        
        self.assertEqual(len(symbols), 2)
        self.assertIn('BTCUSDT', symbols)
        self.assertIn('ADAUSDT', symbols)
    
    def test_empty_data(self):
        """Тест обработки пустых данных."""
        result = self.filter.filter_by_volume([])
        self.assertEqual(len(result), 0)
    
    def test_invalid_data(self):
        """Тест обработки некорректных данных."""
        invalid_data = [
            {
                'symbol': 'INVALID1',
                'quoteVolume': 'not_a_number',
                'priceChangePercent': '1.0',
                'lastPrice': '100.0'
            },
            {
                'symbol': 'INVALID2',
                'quoteVolume': None,
                'priceChangePercent': '1.0',
                'lastPrice': '100.0'
            }
        ]
        
        result = self.filter.filter_by_volume(invalid_data)
        self.assertEqual(len(result), 0)


if __name__ == '__main__':
    unittest.main()