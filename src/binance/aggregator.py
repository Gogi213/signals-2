"""
Модуль для агрегации trades в 1-секундные свечи.

Агрегирует trades + закрывает свечи по таймеру (worker thread).
Следует принципам YAGNI и KISS из code-expert.md.
"""

import logging
import threading
import time
from typing import Dict, Optional, Callable
from .candles import Candle, get_candle_timestamp

logger = logging.getLogger(__name__)


class SimpleCandleAggregator:
    """
    Простой агрегатор свечей.

    Агрегирует trades в 1-секундные OHLCV свечи, автоматически закрывает
    свечи по таймеру (worker thread) для предотвращения пропусков интервалов.

    Архитектура: trades → active_candles → worker (timer) → callback(candle)
    """

    def __init__(
        self,
        interval_seconds: int = 1,
        on_candle_complete: Optional[Callable[[Candle], None]] = None,
        check_interval: float = 1.0,
        market_print_threshold_usd: float = 50.0
    ):
        """
        Инициализация агрегатора.

        Args:
            interval_seconds: Интервал свечи в секундах
            on_candle_complete: Callback для завершенных свечей
            check_interval: Интервал проверки истечения свечей (секунды)
            market_print_threshold_usd: Порог для определения крупной сделки (в USDT)
        """
        self.interval_seconds = interval_seconds
        self.market_print_threshold_usd = market_print_threshold_usd
        self.active_candles: Dict[str, Candle] = {}
        self.on_candle_complete = on_candle_complete
        self.check_interval = check_interval
        # Lock per symbol для параллельной обработки разных символов
        self._symbol_locks: Dict[str, threading.Lock] = {}
        self._locks_lock = threading.Lock()  # Защита для создания новых locks
        self._running = False
        self._worker_thread = None

        logger.info(
            f"SimpleCandleAggregator инициализирован (интервал {interval_seconds}с, "
            f"принт > ${market_print_threshold_usd}, lock per symbol)"
        )

    def add_trade(self, trade: Dict) -> bool:
        """
        Добавление trade в агрегатор.

        Args:
            trade: Словарь с данными о сделке от TradeCollector.
                   Ожидаемые ключи: 'symbol', 'price', 'quantity', 'time', 'is_buyer_maker'.

        Returns:
            True если trade обработан успешно
        """
        symbol = trade['symbol']
        price = trade['price']
        quantity = trade['quantity']
        timestamp = trade['time']
        is_buyer_maker = trade['is_buyer_maker']

        # Валидация trade данных (defense-in-depth)
        if price <= 0 or quantity <= 0:
            logger.warning(
                f"Aggregator filtered invalid trade: {symbol} "
                f"price={price} qty={quantity}"
            )
            return False

        try:
            # Получаем или создаём lock для символа (thread-safe)
            with self._locks_lock:
                if symbol not in self._symbol_locks:
                    self._symbol_locks[symbol] = threading.Lock()
                symbol_lock = self._symbol_locks[symbol]

            # Блокируем только данный символ (не весь aggregator)
            with symbol_lock:
                # Определяем временную метку начала свечи
                candle_timestamp = get_candle_timestamp(timestamp, self.interval_seconds)

                # Проверяем, есть ли активная свеча для этого символа
                completed_candle = None
                if symbol in self.active_candles:
                    current_candle = self.active_candles[symbol]
                    if current_candle.timestamp != candle_timestamp:
                        # Время свечи изменилось, закрываем предыдущую
                        completed_candle = current_candle
                        logger.debug(f"Завершена свеча для {symbol}: {completed_candle.to_dict()}")

                # Создаем новую свечу или обновляем существующую
                if symbol not in self.active_candles or completed_candle:
                    # Создаем свечу сразу с правильными значениями
                    new_candle = Candle(
                        symbol=symbol,
                        timestamp=candle_timestamp,
                        open=price,
                        high=price,
                        low=price,
                        close=price,
                        volume=quantity,
                        trades_count=1,
                        direction=None,
                        long_prints=0.0,
                        short_prints=0.0,
                        first_high_time=timestamp,  # Первая сделка определяет high
                        first_low_time=timestamp    # Первая сделка определяет low
                    )

                    # CRITICAL DEBUG: Verify candle was created correctly
                    if new_candle.low == 0 and price > 0:
                        logger.error(
                            f"🔴 BUG CAUGHT! Candle created with low=0 despite price={price}! "
                            f"Symbol={symbol}, candle.low={new_candle.low}"
                        )

                    self.active_candles[symbol] = new_candle
                    logger.debug(f"Создана новая свеча для {symbol} в {candle_timestamp}")
                else:
                    # Обновляем существующую свечу
                    active_candle = self.active_candles[symbol]
                    old_low = active_candle.low

                    # CRITICAL: Check BEFORE min()
                    if active_candle.low == 0:
                        logger.error(
                            f"🔴 FOUND IT! {symbol} active_candle.low is ALREADY 0 before min()! "
                            f"This should NEVER happen! trades={active_candle.trades_count}"
                        )

                    # Отслеживаем время первого достижения high
                    if price > active_candle.high and active_candle.first_high_time is None:
                        active_candle.first_high_time = timestamp
                    
                    # Отслеживаем время первого достижения low
                    if price < active_candle.low and active_candle.first_low_time is None:
                        active_candle.first_low_time = timestamp

                    active_candle.high = max(active_candle.high, price)
                    new_low = min(active_candle.low, price)

                    # CRITICAL: Check AFTER min()
                    if new_low == 0 and active_candle.low > 0 and price > 0:
                        logger.error(
                            f"🔴 MATH BUG! min({active_candle.low}, {price}) = {new_low}! "
                            f"Symbol={symbol}, type(low)={type(active_candle.low)}, type(price)={type(price)}"
                        )

                    active_candle.low = new_low
                    active_candle.close = price
                    active_candle.volume += quantity
                    active_candle.trades_count += 1

                    # Подсчет объемов принтов (только для сделок выше порога)
                    trade_value = price * quantity
                    if trade_value >= self.market_print_threshold_usd:
                        if is_buyer_maker:
                            # Покупатель - мейкер (пассивный), значит, продавец - тейкер (агрессор)
                            # Это short-принт (агрессивная продажа)
                            active_candle.short_prints += quantity
                        else:
                            # Покупатель - тейкер (агрессор)
                            # Это long-принт (агрессивная покупка)
                            active_candle.long_prints += quantity

            # Вызываем callback вне lock для избежания deadlock
            if completed_candle and self.on_candle_complete:
                # Определяем направление перед вызовом callback
                self._finalize_candle(completed_candle)
                self.on_candle_complete(completed_candle)

            return True
        except Exception as e:
            logger.error(f"Ошибка при обработке trade для {symbol}: {e}")
            return False

    def start(self):
        """Запуск worker для автоматического закрытия свечей по таймеру."""
        if self._running:
            logger.warning("Агрегатор уже запущен")
            return

        self._running = True

        def worker():
            """Worker для проверки и закрытия истекших свечей."""
            while self._running:
                try:
                    self._check_expired_candles()
                    time.sleep(self.check_interval)
                except Exception as e:
                    logger.error(f"Ошибка в worker агрегатора: {e}")
                    time.sleep(self.check_interval)

        self._worker_thread = threading.Thread(target=worker, daemon=True)
        self._worker_thread.start()
        logger.info(f"Worker агрегатора запущен (проверка каждые {self.check_interval}с)")

    def stop(self):
        """Остановка worker и принудительное закрытие всех активных свечей."""
        self._running = False

        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=2.0)

        # Принудительно закрываем все активные свечи
        # Получаем все символы
        symbols = list(self.active_candles.keys())
        closed_candles = {}

        for symbol in symbols:
            if symbol in self._symbol_locks:
                with self._symbol_locks[symbol]:
                    if symbol in self.active_candles:
                        closed_candles[symbol] = self.active_candles.pop(symbol)

        logger.info(f"Принудительно закрыто {len(closed_candles)} свечей")

        # Вызываем callbacks вне lock
        if self.on_candle_complete:
            for candle in closed_candles.values():
                # Определяем направление перед вызовом callback
                self._finalize_candle(candle)
                self.on_candle_complete(candle)

        logger.info("Агрегатор остановлен")

    def _check_expired_candles(self):
        """Проверка и закрытие свечей, у которых истекло время."""
        current_time = int(time.time() * 1000)

        # Получаем список символов (не требует lock - read-only операция на keys)
        symbols = list(self.active_candles.keys())

        for symbol in symbols:
            # Получаем lock для конкретного символа
            if symbol not in self._symbol_locks:
                continue

            symbol_lock = self._symbol_locks[symbol]

            with symbol_lock:
                active_candle = self.active_candles.get(symbol)

                if not active_candle:
                    continue

                # Вычисляем время окончания свечи
                candle_end_time = active_candle.timestamp + (self.interval_seconds * 1000)

                # Если время истекло, закрываем свечу
                if current_time >= candle_end_time:
                    closed_candle = self.active_candles.pop(symbol)
                    logger.debug(f"Автоматически закрыта свеча для {symbol} (timer)")
                else:
                    closed_candle = None

            # Вызываем callback вне lock
            if closed_candle and self.on_candle_complete:
                # Определяем направление перед вызовом callback
                self._finalize_candle(closed_candle)
                self.on_candle_complete(closed_candle)

    def get_active_symbols(self) -> list:
        """
        Получение списка символов с активными свечами.

        Returns:
            Список символов
        """
        # Read-only операция, не требует lock
        return list(self.active_candles.keys())

    def _finalize_candle(self, candle: Candle) -> None:
        """
        Выполняет финальные расчеты для свечи перед ее отправкой.
        - Расчет HLdir
        - Определение направления (direction)
        """
        # 1. Расчет HLdir
        candle_range = candle.high - candle.low
        if candle_range > 0:
            # Формула: (close - low) / (high - low)
            # Результат от 0 (закрытие на минимуме) до 1 (закрытие на максимуме)
            candle.HLdir = (candle.close - candle.low) / candle_range
        else:
            # Если диапазон 0, цена не менялась. Считаем, что закрытие было посередине.
            candle.HLdir = 0.5

        # 2. Определение направления (direction)
        if candle.first_high_time is None or candle.first_low_time is None:
            # Если не удалось определить время, используем OHLC
            if candle.close > candle.open:
                candle.direction = 1
            elif candle.close < candle.open:
                candle.direction = 0
            else:
                candle.direction = None
        else:
            # Сравниваем время достижения high и low
            if candle.first_high_time < candle.first_low_time:
                candle.direction = 1  # High достигнут раньше
            elif candle.first_low_time < candle.first_high_time:
                candle.direction = 0  # Low достигнут раньше
            else:
                # Если времена одинаковы, используем OHLC
                if candle.close > candle.open:
                    candle.direction = 1
                elif candle.close < candle.open:
                    candle.direction = 0
                else:
                    candle.direction = None
