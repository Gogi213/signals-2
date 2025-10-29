"""
Генератор торговых сигналов на основе стратегии консолидации и подтверждения направления.

Реализует Этапы 1 и 2 из `signals.txt`.

Этап 1: Генерация "сигнала-кандидата" (CONSOLIDATION)
- Низкий объем, узкий диапазон, минимальная волатильность, недавний рост.

Этап 2: Подтверждение направления (LONG/SHORT)
- Анализ "принтов" (соотношение long/short prints).
- Анализ индикатора `HLdir`.
- Комбинированная логика входа (`entry_logic_mode`).
"""

import logging
import numpy as np
from typing import Dict, Optional
from .candles import Candle
from .rolling_window import RollingWindow

logger = logging.getLogger(__name__)


class SignalGenerator:
    """
    Генерирует направленные торговые сигналы (LONG/SHORT), комбинируя
    поиск консолидаций (Этап 1) и подтверждение направления (Этап 2).
    """

    def __init__(
        self,
        window_size: int = 60,
        vol_period: int = 20,
        vol_pctl: float = 1.0,
        range_period: int = 20,
        rng_pctl: float = 1.0,
        natr_period: int = 10,
        natr_min: float = 0.35,
        lookback_period: int = 20,
        min_growth_pct: float = 1.0,
        # Параметры для Этапа 2: Подтверждение направления
        prints_analysis_period: int = 2,
        prints_threshold_ratio: float = 1.0,
        hldir_window: int = 10,
        hldir_offset: int = 0,
        entry_logic_mode: str = "Принты и HLdir"
    ):
        """
        Инициализация генератора.
        """
        # Параметры Этапа 1
        self.window_size = max(window_size, lookback_period + 1, natr_period + 1)
        self.vol_period = vol_period
        self.vol_pctl = vol_pctl
        self.range_period = range_period
        self.rng_pctl = rng_pctl
        self.natr_period = natr_period
        self.natr_min = natr_min
        self.lookback_period = lookback_period
        self.min_growth_pct = min_growth_pct

        # Параметры Этапа 2
        self.prints_analysis_period = prints_analysis_period
        self.prints_threshold_ratio = prints_threshold_ratio
        self.hldir_window = hldir_window
        self.hldir_offset = hldir_offset
        self.entry_logic_mode = entry_logic_mode

        self.windows: Dict[str, RollingWindow] = {}
        self.last_check_details: Optional[Dict] = None  # Детали последней проверки

        logger.info(
            f"SignalGenerator инициализирован: "
            f"window={self.window_size}, vol_period={vol_period}, "
            f"range_period={range_period}, natr_period={natr_period}, "
            f"lookback={lookback_period}"
        )

    def on_candle(self, candle: Candle) -> Optional[str]:
        """
        Обработка новой свечи, проверка на сигнал-кандидат и определение направления.
        """
        # Создаем window для символа если нужно
        if candle.symbol not in self.windows:
            self.windows[candle.symbol] = RollingWindow(self.window_size)

        # Добавляем свечу в window
        window = self.windows[candle.symbol]
        window.add_candle(candle)

        # Проверяем, достаточно ли данных для самого длинного периода
        required_data_length = max(self.lookback_period + 1, self.natr_period + 1)
        if len(window) < required_data_length:
            self.last_check_details = {
                'insufficient_data': True,
                'candles_have': len(window),
                'candles_need': required_data_length
            }
            return None

        # Получаем все данные в виде NumPy массивов
        data = window.get_data()

        # Проверяем все условия и собираем детали
        low_vol, vol_details = self._check_low_volume(data)
        narrow_rng, rng_details = self._check_narrow_range(data)
        high_natr, natr_details = self._check_high_natr(data)
        growth_ok, growth_details = self._check_growth_filter(data)

        # Сохраняем детали последней проверки
        self.last_check_details = {
            'lowVol': bool(low_vol),
            'vol_value': float(vol_details['value']),
            'vol_threshold': float(vol_details['threshold']),
            'narrowRng': bool(narrow_rng),
            'rng_value': float(rng_details['value']),
            'rng_threshold': float(rng_details['threshold']),
            'highNatr': bool(high_natr),
            'natr_value': float(natr_details['value']),
            'natr_threshold': float(self.natr_min),
            'growthOk': bool(growth_ok),
            'growth_value': float(growth_details['value']),
            'growth_threshold': float(self.min_growth_pct),
            'insufficient_data': False
        }

        # Этап 1: Проверка на "сигнал-кандидат"
        is_candidate = low_vol and narrow_rng and high_natr and growth_ok
        if not is_candidate:
            return None

        logger.info(f"{candle.symbol}: CONSOLIDATION signal candidate found. Checking for direction...")

        # Этап 2: Подтверждение направления
        direction = self._determine_direction(data)

        if direction:
            logger.info(f"{candle.symbol}: Direction confirmed: {direction}. Final signal!")
            return direction

        return None

    def _check_low_volume(self, data: Dict[str, np.ndarray]):
        """Проверка условия низкого объема (полностью на NumPy)."""
        if len(data['volume']) < self.vol_period:
            return False, {'value': data['volume'][-1], 'threshold': 0}

        period_volumes = data['volume'][-self.vol_period:]
        current_volume = period_volumes[-1]

        threshold = np.percentile(period_volumes, self.vol_pctl)
        result = current_volume <= threshold

        details = {'value': current_volume, 'threshold': threshold}
        return result, details

    def _check_narrow_range(self, data: Dict[str, np.ndarray]):
        """Проверка условия узкого диапазона (полностью на NumPy)."""
        if len(data['high']) < self.range_period:
            return False, {'value': (data['high'][-1] - data['low'][-1]), 'threshold': 0}

        period_highs = data['high'][-self.range_period:]
        period_lows = data['low'][-self.range_period:]
        ranges = period_highs - period_lows
        current_range = ranges[-1]

        threshold = np.percentile(ranges, self.rng_pctl)
        result = current_range <= threshold

        details = {'value': current_range, 'threshold': threshold}
        return result, details

    def _check_high_natr(self, data: Dict[str, np.ndarray]):
        """Проверка условия высокого NATR (полностью на NumPy)."""
        if len(data['close']) < self.natr_period + 1:
            return False, {'value': 0.0, 'threshold': self.natr_min}

        # Векторизованный расчет ATR
        atr = self._calculate_atr_vectorized(data)
        if atr == 0:
            return False, {'value': 0.0, 'threshold': self.natr_min}

        current_close = data['close'][-1]
        natr = (atr / current_close) * 100

        result = natr > self.natr_min
        details = {'value': natr, 'threshold': self.natr_min}
        return result, details

    def _calculate_atr_vectorized(self, data: Dict[str, np.ndarray]) -> float:
        """Векторизованный расчет ATR по методу Уайлдера (MMA) на чистом NumPy."""
        high = data['high']
        low = data['low']
        close = data['close']

        # True Range
        tr1 = high - low
        tr2 = np.abs(high - np.roll(close, 1))
        tr3 = np.abs(low - np.roll(close, 1))
        
        tr = np.maximum.reduce([tr1, tr2, tr3])
        tr[0] = np.nan # Первый TR невалиден

        # Расчет ATR итеративно (MMA)
        # Первый ATR - это простое среднее за период
        first_atr_period_values = tr[1:self.natr_period + 1]
        if len(first_atr_period_values) < self.natr_period:
            return 0.0 # Недостаточно данных для первого ATR

        atr = np.nanmean(first_atr_period_values)

        # Последующие значения рассчитываются по формуле MMA
        for i in range(self.natr_period + 1, len(tr)):
            atr = (atr * (self.natr_period - 1) + tr[i]) / self.natr_period
        
        return atr


    def _check_growth_filter(self, data: Dict[str, np.ndarray]):
        """Проверка фильтра роста (полностью на NumPy)."""
        if len(data['close']) < self.lookback_period + 1:
            return False, {'value': 0.0, 'threshold': self.min_growth_pct}

        current_close = data['close'][-1]
        lookback_close = data['close'][-self.lookback_period - 1]

        if lookback_close == 0:
            return False, {'value': 0.0, 'threshold': self.min_growth_pct}

        growth_pct = (current_close - lookback_close) / lookback_close * 100
        result = growth_pct >= self.min_growth_pct
        details = {'value': growth_pct, 'threshold': self.min_growth_pct}
        return result, details

    def get_window(self, symbol: str) -> Optional[RollingWindow]:
        """Получение окна для символа."""
        return self.windows.get(symbol)

    def get_last_signal_details(self) -> Optional[Dict]:
        """Получение деталей последней проверки сигнала."""
        return self.last_check_details

    def get_stats(self) -> Dict[str, int]:
        """Получение статистики по окнам."""
        return {symbol: len(window) for symbol, window in self.windows.items()}

    def _determine_direction(self, data: Dict[str, np.ndarray]) -> Optional[str]:
        """Определяет направление (LONG/SHORT) для сигнала-кандидата."""
        prints_dir = self._check_prints_direction(data)
        hldir_dir = self._check_hldir_direction(data)

        if self.entry_logic_mode == "Принты и HLdir":
            if prints_dir and prints_dir == hldir_dir:
                return prints_dir
        elif self.entry_logic_mode == "Только по принтам":
            return prints_dir
        elif self.entry_logic_mode == "Только по HLdir":
            return hldir_dir

        return None

    def _check_prints_direction(self, data: Dict[str, np.ndarray]) -> Optional[str]:
        """Анализ "принтов" для определения направления (полностью на NumPy)."""
        if len(data['long_prints']) < self.prints_analysis_period:
            return None

        period_long = data['long_prints'][-self.prints_analysis_period:]
        period_short = data['short_prints'][-self.prints_analysis_period:]

        sum_long = np.sum(period_long)
        sum_short = np.sum(period_short)

        if sum_short == 0:
            return "LONG" if sum_long > 0 else None

        ratio = sum_long / sum_short

        if ratio > self.prints_threshold_ratio:
            return "LONG"
        if ratio < 1 / self.prints_threshold_ratio:
            return "SHORT"

        return None

    def _check_hldir_direction(self, data: Dict[str, np.ndarray]) -> Optional[str]:
        """Анализ `HLdir` для определения направления (полностью на NumPy)."""
        hldir_data = data['HLdir']
        
        window_end = len(hldir_data) - self.hldir_offset
        window_start = window_end - self.hldir_window

        if window_start < 0:
            return None

        period_hldir = hldir_data[window_start:window_end]
        
        # Игнорируем NaN значения при расчете среднего
        avg_hldir = np.nanmean(period_hldir)

        if np.isnan(avg_hldir):
            return None

        return "LONG" if avg_hldir > 0.5 else "SHORT"
