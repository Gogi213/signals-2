"""
Rolling Window для хранения N последних свечей.

Оптимизированная реализация с использованием NumPy для высокой производительности.
Хранит данные в виде кольцевых буферов NumPy, что исключает накладные
расходы на преобразование объектов Python в массивы при каждом вычислении.
"""

import numpy as np
from typing import Dict
from .candles import Candle


class RollingWindow:
    """
    Хранит N последних значений свечей в виде кольцевых буферов NumPy.

    Эта структура данных позволяет эффективно добавлять новые значения и получать
    срез данных в виде готовых NumPy-массивов, что идеально для
    векторизованных вычислений в SignalGenerator.
    """

    # Определяем поля и их типы для NumPy
    FIELD_DTYPES = {
        'open': np.float64,
        'high': np.float64,
        'low': np.float64,
        'close': np.float64,
        'volume': np.float64,
        'trades_count': np.int64,
        'long_prints': np.float64,
        'short_prints': np.float64,
        'HLdir': np.float64,
    }

    def __init__(self, window_size: int):
        """
        Инициализация окна.

        Args:
            window_size: Количество свечей в окне.
        """
        self.window_size = window_size
        self.fields = list(self.FIELD_DTYPES.keys())

        # Инициализируем кольцевые буферы
        self.data: Dict[str, np.ndarray] = {
            field: np.zeros(window_size, dtype=dtype)
            for field, dtype in self.FIELD_DTYPES.items()
        }
        
        # Указатель на последнюю добавленную позицию
        self.pointer = -1
        # Фактическое количество элементов в окне
        self._size = 0

    def add_candle(self, candle: Candle) -> None:
        """
        Добавление свечи в окно.

        Args:
            candle: Свеча для добавления.
        """
        # Сдвигаем указатель по кольцу
        self.pointer = (self.pointer + 1) % self.window_size

        # Обновляем данные в массивах
        for field in self.fields:
            value = getattr(candle, field, 0.0)
            # Используем NaN для отсутствующих значений в float массивах
            if value is None:
                value = np.nan
            self.data[field][self.pointer] = value

        # Увеличиваем размер, пока окно не заполнится
        if self._size < self.window_size:
            self._size += 1

    def get_data(self) -> Dict[str, np.ndarray]:
        """
        Получение всех данных из окна в виде словаря NumPy-массивов.

        Массивы упорядочены от старых данных к новым.

        Returns:
            Словарь, где ключ - имя поля, значение - NumPy-массив.
        """
        if self._size == 0:
            return {field: np.array([], dtype=self.FIELD_DTYPES[field]) for field in self.fields}

        # Если буфер еще не "обернулся"
        if self._size < self.window_size:
            return {
                field: self.data[field][:self._size]
                for field in self.fields
            }
        
        # Если буфер "обернулся", нужно собрать данные из двух частей.
        # Порядок: от (pointer + 1) до конца, затем от начала до pointer.
        indices = np.roll(np.arange(self.window_size), -self.pointer - 1)
        
        return {
            field: self.data[field][indices]
            for field in self.fields
        }

    def get_latest_candle_values(self) -> Dict[str, float]:
        """
        Получение значений последней добавленной свечи.
        """
        if self._size == 0:
            return {field: 0.0 for field in self.fields}
        
        return {
            field: self.data[field][self.pointer]
            for field in self.fields
        }

    def is_full(self) -> bool:
        """
        Проверка заполненности окна.

        Returns:
            True если окно заполнено.
        """
        return self._size == self.window_size

    def __len__(self) -> int:
        """Возвращает количество свечей в окне."""
        return self._size

    def clear(self) -> None:
        """Очистка окна."""
        for field in self.fields:
            self.data[field].fill(0)
        self.pointer = -1
        self._size = 0
