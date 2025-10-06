"""
Модуль сбора trades с Binance фьючерсов.
Следует принципам из code-expert.md: простота, минимальные зависимости.
"""

from typing import Dict, List, Optional, Callable
import logging

from .client import BinanceWebSocketClient
from .filters import VolumeFilter

logger = logging.getLogger(__name__)


class TradeCollector:
    """Собирает trades с фьючерсного рынка Binance."""

    def __init__(
        self,
        min_volume_usd: float = 100_000_000,
        blacklist: Optional[List[str]] = None
    ):
        """
        Инициализация сборщика trades.

        Args:
            min_volume_usd: Минимальный суточный объем для фильтрации
            blacklist: Список символов для исключения
        """
        self.client = BinanceWebSocketClient()
        self.filter = VolumeFilter(min_volume_usd)
        self.min_volume_usd = min_volume_usd
        self.blacklist = set(blacklist) if blacklist else set()
        self.is_running = False
        self.symbols: List[str] = []
        self.trade_callbacks: List[Callable] = []
    
    def add_trade_callback(self, callback: Callable) -> None:
        """Добавляет callback для обработки новых trades."""
        self.trade_callbacks.append(callback)
    
    def initialize_symbols(self) -> bool:
        """
        Инициализирует список символов для сбора данных.
        
        Returns:
            True если инициализация успешна
        """
        logger.info("Получение списка фьючерсных инструментов...")
        
        # Получение 24-часовой статистики
        ticker_data = self.client.get_24hr_ticker()
        if not ticker_data:
            logger.error("Не удалось получить данные о тикерах")
            return False
        
        # Фильтрация по объему
        filtered_symbols = self.filter.filter_by_volume(ticker_data)
        if not filtered_symbols:
            logger.error("Нет инструментов с объемом выше порога")
            return False

        # Извлечение названий символов
        symbols = self.filter.extract_symbol_names(filtered_symbols)

        # Фильтрация только USDT пар
        symbols_before_usdt = len(symbols)
        symbols = [s for s in symbols if s.endswith('USDT')]
        non_usdt_count = symbols_before_usdt - len(symbols)
        if non_usdt_count > 0:
            logger.info(f"Отфильтровано {non_usdt_count} не-USDT пар (USDC, BUSD и т.д.)")

        # Фильтрация по blacklist
        if self.blacklist:
            symbols_before = len(symbols)
            symbols = [s for s in symbols if s not in self.blacklist]
            blacklisted_count = symbols_before - len(symbols)
            if blacklisted_count > 0:
                logger.info(f"Исключено {blacklisted_count} монет из blacklist")

        self.symbols = symbols
        logger.info(f"Отобрано {len(self.symbols)} инструментов для сбора trades")

        return True
    
    def start_collection(self) -> bool:
        """
        Запускает сбор trades.
        
        Returns:
            True если сбор запущен успешно
        """
        if self.is_running:
            logger.warning("Сбор trades уже запущен")
            return True
        
        # Инициализация символов
        if not self.symbols and not self.initialize_symbols():
            return False
        
        # Подключение к WebSocket
        logger.info("Подключение к Binance WebSocket...")
        if not self.client.connect():
            logger.error("Не удалось подключиться к WebSocket")
            return False
        
        # Добавление callback для trades
        self.client.add_callback('trade', self._handle_trade)
        
        # Подписка на trades для всех символов одной командой
        self.client.subscribe_to_trades(self.symbols)
        
        self.is_running = True
        logger.info(f"Сбор trades запущен для {len(self.symbols)} инструментов")
        return True
    
    def stop_collection(self) -> None:
        """Останавливает сбор trades."""
        if not self.is_running:
            return

        self.is_running = False
        self.client.close()
        logger.info("Сбор trades остановлен")
    
    def _handle_trade(self, data: Dict) -> None:
        """
        Обрабатывает входящие данные о trades.

        Args:
            data: Данные о trade от WebSocket
        """
        try:
            trade_data = data.get('data', {})
            if not trade_data:
                return

            # Извлечение основных полей
            processed_trade = {
                'symbol': trade_data.get('s'),
                'price': float(trade_data.get('p', 0)),
                'quantity': float(trade_data.get('q', 0)),
                'time': trade_data.get('T'),
                'is_buyer_maker': trade_data.get('m', False)
            }

            # Валидация trade данных - отбрасываем невалидные trades
            if processed_trade['price'] <= 0 or processed_trade['quantity'] <= 0:
                logger.warning(
                    f"Invalid trade data filtered: {processed_trade['symbol']} "
                    f"price={processed_trade['price']} qty={processed_trade['quantity']}"
                )
                return

            if processed_trade['time'] is None:
                logger.warning(f"Trade without timestamp filtered: {processed_trade['symbol']}")
                return

            # Вызов callbacks
            for callback in self.trade_callbacks:
                try:
                    callback(processed_trade)
                except Exception as e:
                    logger.error(f"Ошибка в callback для trade: {e}")

        except (ValueError, TypeError) as e:
            logger.error(f"Ошибка обработки trade: {e}")

    def get_symbols_count(self) -> int:
        """Возвращает количество отслеживаемых символов."""
        return len(self.symbols)


# Пример использования
if __name__ == "__main__":
    import time

    logging.basicConfig(level=logging.INFO)

    def trade_handler(trade: Dict) -> None:
        """Пример обработчика trades."""
        symbol = trade['symbol']
        price = trade['price']
        quantity = trade['quantity']
        logger.info(f"Trade: {symbol} - {quantity} @ {price}")

    # Создание и запуск сборщика
    collector = TradeCollector()
    collector.add_trade_callback(trade_handler)

    try:
        if collector.start_collection():
            # Сбор данных в течение 60 секунд
            time.sleep(60)
        else:
            logger.error("Не удалось запустить сбор trades")
    except KeyboardInterrupt:
        logger.info("Прерывание пользователем")
    finally:
        collector.stop_collection()