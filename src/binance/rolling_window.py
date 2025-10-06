"""
Rolling Window для хранения N последних свечей.

Минимальная реализация для генерации сигналов.
"""

from collections import deque
from typing import List, Optional
from .candles import Candle


class RollingWindow:
    """
    Хранит N последних свечей для символа.

    Используется для расчета индикаторов и генерации сигналов.
    """

    def __init__(self, window_size: int = 20):
        """
        Инициализация окна.

        Args:
            window_size: Количество свечей в окне
        """
        self.window_size = window_size
        self.candles: deque = deque(maxlen=window_size)

    def add_candle(self, candle: Candle) -> None:
        """
        Добавление свечи в окно.

        Args:
            candle: Свеча для добавления
        """
        self.candles.append(candle)

    def get_candles(self) -> List[Candle]:
        """
        Получение всех свечей в окне.

        Returns:
            Список свечей (от старых к новым)
        """
        return list(self.candles)

    def get_latest(self, count: int = 1) -> List[Candle]:
        """
        Получение последних N свечей.

        Args:
            count: Количество свечей

        Returns:
            Список последних свечей
        """
        if count > len(self.candles):
            return list(self.candles)
        return list(self.candles)[-count:]

    def is_full(self) -> bool:
        """
        Проверка заполненности окна.

        Returns:
            True если окно заполнено
        """
        return len(self.candles) == self.window_size

    def __len__(self) -> int:
        """Возвращает количество свечей в окне."""
        return len(self.candles)

    def clear(self) -> None:
        """Очистка окна."""
        self.candles.clear()
