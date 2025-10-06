"""
Модуль для логирования проблемных свечей и сигналов.

- troubles/: свечи с нулями в OHLCV
- signals/passed/: сигналы, которые сработали
- signals/failed/: свечи, по которым сигнал не сработал
"""

import json
import logging
from pathlib import Path
from typing import Optional
from datetime import datetime
from .candles import Candle

logger = logging.getLogger(__name__)


class DataLogger:
    """Логирует проблемные свечи и сигналы в файлы."""

    def __init__(self, base_dir: str = "."):
        """
        Инициализация логгера.

        Args:
            base_dir: Базовая директория для сохранения
        """
        self.base_path = Path(base_dir)
        self.troubles_dir = self.base_path / "data" / "troubles"
        self.signals_dir = self.base_path / "data" / "signals"

        # Создание директорий
        self.troubles_dir.mkdir(parents=True, exist_ok=True)
        self.signals_dir.mkdir(parents=True, exist_ok=True)

        # Пути к файлам сигналов
        self.passed_file = self.signals_dir / "passed"
        self.failed_file = self.signals_dir / "failed"

        logger.info(f"DataLogger инициализирован: {self.base_path.absolute()}")

    def has_zero_in_ohlcv(self, candle: Candle) -> bool:
        """
        Проверяет наличие нулей в OHLCV.

        Args:
            candle: Свеча для проверки

        Returns:
            True если есть хотя бы один ноль в OHLCV
        """
        return (
            candle.open == 0 or
            candle.high == 0 or
            candle.low == 0 or
            candle.close == 0 or
            candle.volume == 0
        )

    def log_trouble(self, candle: Candle) -> None:
        """
        Сохраняет проблемную свечу (с нулями в OHLCV).

        Args:
            candle: Свеча с нулями
        """
        try:
            # Формат: trouble_SYMBOL_TIMESTAMP.json
            timestamp_str = datetime.fromtimestamp(candle.timestamp / 1000).strftime('%Y%m%d_%H%M%S')
            filename = f"trouble_{candle.symbol}_{timestamp_str}.json"
            filepath = self.troubles_dir / filename

            # Читаемые timestamps
            candle_time = datetime.fromtimestamp(candle.timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S')
            logged_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            # Сохранение с дополнительной информацией
            data = {
                'symbol': candle.symbol,
                'time': candle_time,
                'open': candle.open,
                'high': candle.high,
                'low': candle.low,
                'close': candle.close,
                'volume': candle.volume,
                'trades_count': candle.trades_count,
                'logged_at': logged_time,
                'issue': 'zero_in_ohlcv'
            }

            with open(filepath, 'w') as f:
                json.dump(data, f)  # Одна строка, без indent

            logger.warning(f"Проблемная свеча сохранена: {filename}")

        except Exception as e:
            logger.error(f"Ошибка сохранения trouble для {candle.symbol}: {e}")

    def log_signal(self, candle: Candle, signal_result: Optional[str], details: Optional[dict] = None) -> None:
        """
        Сохраняет результат проверки сигнала.

        Args:
            candle: Свеча, которая проверялась
            signal_result: Результат ('CONSOLIDATION' или None)
            details: Дополнительная информация о проверке (пороги и значения)
        """
        try:
            # Выбор файла в зависимости от результата
            if signal_result:
                filepath = self.passed_file
                status = "passed"
            else:
                filepath = self.failed_file
                status = "failed"

            # Читаемые timestamps
            candle_time = datetime.fromtimestamp(candle.timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S')
            logged_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            # Формирование упрощенных checks
            simplified_checks = {}
            if details:
                # Проверка на недостаточность данных
                if details.get('insufficient_data'):
                    simplified_checks['insufficient_data'] = [
                        True,
                        f"have {details['candles_have']}, need {details['candles_need']}"
                    ]
                else:
                    # Формат: "checkName": [result, "value|threshold"]
                    # Используем форматирование для избежания научной нотации
                    simplified_checks['lowVol'] = [
                        details['lowVol'],
                        f"{details['vol_value']:.8f}|{details['vol_threshold']:.8f}"
                    ]
                    simplified_checks['narrowRng'] = [
                        details['narrowRng'],
                        f"{details['rng_value']:.8f}|{details['rng_threshold']:.8f}"
                    ]
                    simplified_checks['highNatr'] = [
                        details['highNatr'],
                        f"{details['natr_value']:.8f}|{details['natr_threshold']:.8f}"
                    ]
                    simplified_checks['growthOk'] = [
                        details['growthOk'],
                        f"{details['growth_value']:.8f}|{details['growth_threshold']:.8f}"
                    ]

            # Формирование данных
            data = {
                'symbol': candle.symbol,
                'time': candle_time,
                'status': status,
                'logged_at': logged_time,
                'checks': simplified_checks
            }

            # Запись в файл (append mode)
            with open(filepath, 'a') as f:
                json.dump(data, f)
                f.write('\n')  # Каждый сигнал на новой строке

            if signal_result:
                logger.info(f"Сигнал PASSED: {candle.symbol} {candle_time}")
            else:
                logger.debug(f"Сигнал FAILED: {candle.symbol} {candle_time}")

        except Exception as e:
            logger.error(f"Ошибка сохранения сигнала для {candle.symbol}: {e}")

    def check_and_log_trouble(self, candle: Candle) -> bool:
        """
        Проверяет свечу на наличие нулей и логирует при необходимости.

        Args:
            candle: Свеча для проверки

        Returns:
            True если найдены нули (проблема)
        """
        if self.has_zero_in_ohlcv(candle):
            self.log_trouble(candle)
            return True
        return False
