"""
Модуль фильтрации инструментов по объему торгов.
Следует принципам из code-expert.md: простота, минимальные зависимости.
"""

from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class VolumeFilter:
    """Фильтрует фьючерсные инструменты по суточному объему торгов."""
    
    def __init__(self, min_volume_usd: float = 100_000_000):
        """
        Инициализация фильтра.
        
        Args:
            min_volume_usd: Минимальный суточный объем в USD (по умолчанию 100млн)
        """
        self.min_volume_usd = min_volume_usd
    
    def filter_by_volume(self, ticker_data: List[Dict]) -> List[Dict]:
        """
        Фильтрует инструменты по объему торгов.
        
        Args:
            ticker_data: Список с 24-часовой статистикой по инструментам
            
        Returns:
            Отфильтрованный список инструментов
        """
        if not ticker_data:
            logger.warning("Пустые данные для фильтрации")
            return []
        
        filtered_symbols = []
        
        for ticker in ticker_data:
            try:
                # Получение объема в USD
                volume_usd = float(ticker.get('quoteVolume', 0))
                symbol = ticker.get('symbol', '')
                
                # Фильтрация по объему
                if volume_usd >= self.min_volume_usd:
                    filtered_symbols.append({
                        'symbol': symbol,
                        'volume_usd': volume_usd,
                        'price_change': float(ticker.get('priceChangePercent', 0)),
                        'last_price': float(ticker.get('lastPrice', 0))
                    })
                    
            except (ValueError, TypeError) as e:
                logger.warning(f"Ошибка обработки данных для {ticker.get('symbol', 'unknown')}: {e}")
                continue
        
        logger.info(f"Отфильтровано {len(filtered_symbols)} инструментов из {len(ticker_data)} по объему >${self.min_volume_usd:,}")
        return filtered_symbols
    
    def get_top_volume_symbols(self, ticker_data: List[Dict], limit: int = 20) -> List[Dict]:
        """
        Возвращает топ инструментов по объему.
        
        Args:
            ticker_data: Список с 24-часовой статистикой по инструментам
            limit: Максимальное количество инструментов в результате
            
        Returns:
            Список топ инструментов по объему
        """
        filtered = self.filter_by_volume(ticker_data)
        
        # Сортировка по объему (убывание)
        sorted_by_volume = sorted(filtered, key=lambda x: x['volume_usd'], reverse=True)
        
        return sorted_by_volume[:limit]
    
    def extract_symbol_names(self, filtered_data: List[Dict]) -> List[str]:
        """
        Извлекает только названия символов из отфильтрованных данных.
        
        Args:
            filtered_data: Отфильтрованные данные
            
        Returns:
            Список названий символов
        """
        return [item['symbol'] for item in filtered_data]