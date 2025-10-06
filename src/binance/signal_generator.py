"""
Генератор торговых сигналов на основе стратегии узких консолидаций.

Реализует логику из signals.txt:
- Низкий объем (percentile 5% за 20 баров)
- Узкий диапазон (percentile 5% за 30 баров)
- Высокий NATR (> 0.6%)
- Фильтр роста (>= -0.1% за 50 баров)

Сигнал = (lowVol AND narrowRng AND highNatr) AND growthFilter
"""

import logging
import numpy as np
from typing import Dict, Optional
from .candles import Candle
from .rolling_window import RollingWindow

logger = logging.getLogger(__name__)


class SignalGenerator:
    """
    Генератор сигналов на основе стратегии узких консолидаций.

    Ищет инструменты с:
    - Низким объемом торгов
    - Узким диапазоном цены
    - Высокой нормализованной волатильностью (NATR)
    - Отсутствием сильного падения
    """

    def __init__(
        self,
        window_size: int = 60,
        vol_period: int = 20,
        vol_pctl: float = 1.0,
        range_period: int = 30,
        rng_pctl: float = 1.0,
        natr_period: int = 14,
        natr_min: float = 0.35,
        lookback_period: int = 50,
        min_growth_pct: float = -0.1
    ):
        """
        Инициализация генератора.

        Args:
            window_size: Размер окна для хранения свечей (должен быть >= lookback_period)
            vol_period: Период для расчета процентиля объема
            vol_pctl: Процентиль объема (%)
            range_period: Период для расчета процентиля диапазона
            rng_pctl: Процентиль диапазона (%)
            natr_period: Период для расчета ATR
            natr_min: Минимальный NATR (%)
            lookback_period: Период для расчета роста
            min_growth_pct: Минимальный рост (%)
        """
        self.window_size = max(window_size, lookback_period + 1)
        self.vol_period = vol_period
        self.vol_pctl = vol_pctl
        self.range_period = range_period
        self.rng_pctl = rng_pctl
        self.natr_period = natr_period
        self.natr_min = natr_min
        self.lookback_period = lookback_period
        self.min_growth_pct = min_growth_pct

        self.windows: Dict[str, RollingWindow] = {}
        self.atr_values: Dict[str, float] = {}  # Храним последний ATR для каждого символа
        self.last_check_details: Optional[Dict] = None  # Детали последней проверки

        logger.info(
            f"SignalGenerator инициализирован: "
            f"window={self.window_size}, vol_period={vol_period}, "
            f"range_period={range_period}, natr_period={natr_period}, "
            f"lookback={lookback_period}"
        )

    def on_candle(self, candle: Candle) -> Optional[str]:
        """
        Обработка новой свечи и проверка условий сигнала.

        Args:
            candle: Завершенная свеча

        Returns:
            'CONSOLIDATION' если все условия выполнены, иначе None
        """
        # Создаем window для символа если нужно
        if candle.symbol not in self.windows:
            self.windows[candle.symbol] = RollingWindow(self.window_size)
            self.atr_values[candle.symbol] = 0.0

        # Добавляем свечу в window
        window = self.windows[candle.symbol]
        window.add_candle(candle)

        # Нужно минимум lookback_period + 1 свечей для анализа
        if len(window) < self.lookback_period + 1:
            # Недостаточно данных для анализа
            self.last_check_details = {
                'lowVol': False,
                'vol_value': 0.0,
                'vol_threshold': 0.0,
                'narrowRng': False,
                'rng_value': 0.0,
                'rng_threshold': 0.0,
                'highNatr': False,
                'natr_value': 0.0,
                'natr_threshold': float(self.natr_min),
                'growthOk': False,
                'growth_value': 0.0,
                'growth_threshold': float(self.min_growth_pct),
                'insufficient_data': True,
                'candles_have': len(window),
                'candles_need': self.lookback_period + 1
            }
            return None

        candles = window.get_candles()

        # Проверяем все условия и собираем детали
        low_vol, vol_details = self._check_low_volume(candles)
        narrow_rng, rng_details = self._check_narrow_range(candles)
        high_natr, natr_details = self._check_high_natr(candles, candle.symbol)
        growth_ok, growth_details = self._check_growth_filter(candles)

        # Сохраняем детали последней проверки (конвертируем numpy типы в Python)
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
            'growth_threshold': float(self.min_growth_pct)
        }

        # Логируем детали (для отладки)
        if low_vol and narrow_rng and high_natr:
            logger.debug(
                f"{candle.symbol}: lowVol={low_vol}, narrowRng={narrow_rng}, "
                f"highNatr={high_natr}, growth={growth_ok}"
            )

        # Итоговый сигнал
        if low_vol and narrow_rng and high_natr and growth_ok:
            logger.info(f"{candle.symbol}: CONSOLIDATION signal")
            return "CONSOLIDATION"

        return None

    def _check_low_volume(self, candles: list):
        """
        Проверка условия низкого объема.

        volume <= percentile(volume, vol_period, vol_pctl)

        Returns:
            (bool, dict): (результат проверки, детали)
        """
        current_volume = candles[-1].volume

        # Берем предыдущие vol_period свечей (БЕЗ текущей, чтобы избежать look-ahead bias)
        if len(candles) >= self.vol_period + 1:
            period_candles = candles[-(self.vol_period + 1):-1]
        else:
            period_candles = candles[:-1] if len(candles) > 1 else candles

        volumes = [c.volume for c in period_candles]

        threshold = np.percentile(volumes, self.vol_pctl)
        result = current_volume <= threshold

        details = {
            'value': round(current_volume, 2),
            'threshold': round(threshold, 2)
        }

        return result, details

    def _check_narrow_range(self, candles: list):
        """
        Проверка условия узкого диапазона.

        (high - low) <= percentile(range, range_period, rng_pctl)

        Returns:
            (bool, dict): (результат проверки, детали)
        """
        current_range = candles[-1].high - candles[-1].low

        # Берем предыдущие range_period свечей (БЕЗ текущей, чтобы избежать look-ahead bias)
        if len(candles) >= self.range_period + 1:
            period_candles = candles[-(self.range_period + 1):-1]
        else:
            period_candles = candles[:-1] if len(candles) > 1 else candles

        ranges = [c.high - c.low for c in period_candles]

        threshold = np.percentile(ranges, self.rng_pctl)
        result = current_range <= threshold

        details = {
            'value': float(f"{current_range:.8f}"),
            'threshold': float(f"{threshold:.8f}")
        }

        return result, details

    def _check_high_natr(self, candles: list, symbol: str):
        """
        Проверка условия высокого NATR.

        NATR = (ATR(natr_period, MMA) / close) * 100 > natr_min

        Returns:
            (bool, dict): (результат проверки, детали)
        """
        # Рассчитываем ATR по методу Уайлдера (MMA)
        atr = self._calculate_atr_wilder(candles, symbol)

        if atr == 0:
            details = {'value': 0.0, 'threshold': self.natr_min}
            return False, details

        # NATR = (ATR / close) * 100
        current_close = candles[-1].close
        natr = (atr / current_close) * 100

        result = natr > self.natr_min
        details = {
            'value': round(natr, 4),
            'threshold': self.natr_min
        }

        return result, details

    def _calculate_atr_wilder(self, candles: list, symbol: str) -> float:
        """
        Расчет ATR по методу Уайлдера (Modified Moving Average).

        True Range = max(high-low, |high-prev_close|, |low-prev_close|)
        ATR = MMA(TR, period) = (prev_ATR * (period-1) + TR) / period
        """
        if len(candles) < 2:
            return 0.0

        # Берем нужное количество свечей
        period_candles = candles[-self.natr_period-1:] if len(candles) >= self.natr_period + 1 else candles

        # Рассчитываем True Range для текущей свечи
        current = period_candles[-1]
        prev = period_candles[-2]

        tr = max(
            current.high - current.low,
            abs(current.high - prev.close),
            abs(current.low - prev.close)
        )

        # Инициализация ATR (первый раз)
        if symbol not in self.atr_values or self.atr_values[symbol] == 0:
            # Первый ATR = простое среднее TR за период
            if len(period_candles) >= self.natr_period:
                trs = []
                for i in range(1, len(period_candles)):
                    c = period_candles[i]
                    p = period_candles[i-1]
                    tr_i = max(
                        c.high - c.low,
                        abs(c.high - p.close),
                        abs(c.low - p.close)
                    )
                    trs.append(tr_i)
                self.atr_values[symbol] = sum(trs[-self.natr_period:]) / self.natr_period
            else:
                return 0.0

        # MMA: ATR = (prev_ATR * (period-1) + TR) / period
        prev_atr = self.atr_values[symbol]
        atr = (prev_atr * (self.natr_period - 1) + tr) / self.natr_period
        self.atr_values[symbol] = atr

        return atr

    def _check_growth_filter(self, candles: list):
        """
        Проверка фильтра роста.

        growth_pct = (current_close - close[lookback]) / close[lookback] * 100
        growth_pct >= min_growth_pct

        Returns:
            (bool, dict): (результат проверки, детали)
        """
        if len(candles) < self.lookback_period + 1:
            details = {'value': 0.0, 'threshold': self.min_growth_pct}
            return False, details

        current_close = candles[-1].close
        lookback_close = candles[-self.lookback_period - 1].close

        if lookback_close == 0:
            details = {'value': 0.0, 'threshold': self.min_growth_pct}
            return False, details

        growth_pct = (current_close - lookback_close) / lookback_close * 100

        result = growth_pct >= self.min_growth_pct
        details = {
            'value': round(growth_pct, 4),
            'threshold': self.min_growth_pct
        }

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
