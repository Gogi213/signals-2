"""
Модуль для логирования данных.

- data/OHLC/{symbol}.csv.gz: все свечи по каждому инструменту
- data/troubles/: свечи с нулями в OHLCV
- data/signals/passed.csv: сигналы, которые сработали
- data/signals/failed.csv.gz: свечи, по которым сигнал не сработал

Все логи, кроме прошедших сигналов, пишутся в эффективный, сжатый формат .csv.gz
для экономии места. Прошедшие сигналы для удобства пишутся в обычный .csv.
"""

import csv
import gzip
import logging
from pathlib import Path
from typing import Optional, List, Any, Dict
from datetime import datetime
from .candles import Candle

logger = logging.getLogger(__name__)


class DataLogger:
    """Логирует свечи и сигналы в сжатые CSV файлы."""

    # Определяем заголовки для CSV файлов
    OHLC_HEADER = [
        'timestamp', 'open', 'high', 'low', 'close', 'volume',
        'trades_count', 'HLdir', 'long_prints', 'short_prints'
    ]
    TROUBLE_HEADER = [
        'symbol', 'time', 'logged_at', 'issue',
        'open', 'high', 'low', 'close', 'volume', 'trades_count',
        'direction', 'long_prints', 'short_prints'
    ]
    SIGNAL_HEADER = [
        'symbol', 'time', 'status', 'logged_at',
        'direction', 'long_prints', 'short_prints', 'HLdir',
        'lowVol_ok', 'lowVol_val', 'lowVol_thr',
        'narrowRng_ok', 'narrowRng_val', 'narrowRng_thr',
        'highNatr_ok', 'highNatr_val', 'highNatr_thr',
        'growthOk_ok', 'growthOk_val', 'growthOk_thr',
        'insufficient_data', 'insufficient_data_details'
    ]

    def __init__(self, base_dir: str = "."):
        """
        Инициализация логгера.
        """
        self.base_path = Path(base_dir)
        self.ohlc_dir = self.base_path / "data" / "OHLC"
        self.troubles_dir = self.base_path / "data" / "troubles"
        self.signals_dir = self.base_path / "data" / "signals"

        # Создание директорий
        self.ohlc_dir.mkdir(parents=True, exist_ok=True)
        self.troubles_dir.mkdir(parents=True, exist_ok=True)
        self.signals_dir.mkdir(parents=True, exist_ok=True)

        # Пути к файлам сигналов
        self.passed_file_path = self.signals_dir / "passed.csv"
        self.failed_file_path = self.signals_dir / "failed.csv.gz"

        # Инициализация CSV writers для сигналов
        self._init_csv_writer('passed', self.passed_file_path, self.SIGNAL_HEADER)
        self._init_csv_writer('failed', self.failed_file_path, self.SIGNAL_HEADER)

        # Хранилище для ohlc writers (создаются "лениво")
        self.ohlc_writers: Dict[str, csv.writer] = {}
        self.ohlc_files: Dict[str, gzip.GzipFile] = {}

        logger.info(f"DataLogger инициализирован для записи в .csv.gz: {self.base_path.absolute()}")

    def _init_csv_writer(self, name: str, path: Path, header: List[str]):
        """Инициализирует CSV writer и записывает заголовок, если файл новый."""
        is_new_file = not path.exists() or path.stat().st_size == 0

        if str(path).endswith('.gz'):
            file_handle = gzip.open(path, 'at', newline='')
        else:
            file_handle = open(path, 'a', newline='', encoding='utf-8')

        writer = csv.writer(file_handle)

        if is_new_file:
            writer.writerow(header)
            logger.info(f"Создан новый лог-файл '{path}' с заголовком.")

        setattr(self, f"{name}_writer", writer)
        setattr(self, f"{name}_file", file_handle)

    def log_ohlc(self, candle: Candle):
        """Логирует каждую свечу в отдельный файл для данного инструмента."""
        symbol = candle.symbol
        try:
            # "Ленивая" инициализация writer'а для символа
            if symbol not in self.ohlc_writers:
                filepath = self.ohlc_dir / f"{symbol}.csv.gz"
                is_new = not filepath.exists() or filepath.stat().st_size == 0
                
                file_handle = gzip.open(filepath, 'at', newline='')
                writer = csv.writer(file_handle)
                
                if is_new:
                    writer.writerow(self.OHLC_HEADER)
                
                self.ohlc_writers[symbol] = writer
                self.ohlc_files[symbol] = file_handle

            # Запись данных
            writer = self.ohlc_writers[symbol]
            row = [
                candle.timestamp,
                candle.open, candle.high, candle.low, candle.close, candle.volume,
                candle.trades_count,
                f"{candle.HLdir:.4f}" if candle.HLdir is not None else '',
                f"{candle.long_prints:.2f}",
                f"{candle.short_prints:.2f}"
            ]
            writer.writerow(row)
            self.ohlc_files[symbol].flush()

        except Exception as e:
            logger.error(f"Ошибка сохранения OHLC для {symbol}: {e}")

    def has_zero_in_ohlcv(self, candle: Candle) -> bool:
        """Проверяет наличие нулей в OHLCV."""
        return any(v == 0 for v in [candle.open, candle.high, candle.low, candle.close, candle.volume])

    def log_trouble(self, candle: Candle) -> None:
        """Сохраняет проблемную свечу (с нулями в OHLCV) в .csv.gz."""
        try:
            timestamp_str = datetime.fromtimestamp(candle.timestamp / 1000).strftime('%Y%m%d_%H%M%S')
            filename = f"trouble_{candle.symbol}_{timestamp_str}.csv.gz"
            filepath = self.troubles_dir / filename

            with gzip.open(filepath, 'wt', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(self.TROUBLE_HEADER)
                
                row = [
                    candle.symbol,
                    datetime.fromtimestamp(candle.timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S'),
                    datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'zero_in_ohlcv',
                    candle.open, candle.high, candle.low, candle.close, candle.volume, candle.trades_count,
                    candle.direction, candle.long_prints, candle.short_prints
                ]
                writer.writerow(row)

            logger.warning(f"Проблемная свеча сохранена: {filename}")

        except Exception as e:
            logger.error(f"Ошибка сохранения trouble для {candle.symbol}: {e}")

    def log_signal(self, candle: Candle, signal_result: Optional[str], details: Optional[dict] = None) -> None:
        """Сохраняет результат проверки сигнала в .csv.gz."""
        try:
            writer = self.passed_writer if signal_result else self.failed_writer
            status = "passed" if signal_result else "failed"

            row = self._prepare_signal_row(candle, status, details)
            writer.writerow(row)
            
            file_handle = self.passed_file if signal_result else self.failed_file
            file_handle.flush()

            if signal_result:
                logger.info(f"Сигнал PASSED: {candle.symbol}")
            else:
                logger.debug(f"Сигнал FAILED: {candle.symbol}")

        except Exception as e:
            logger.error(f"Ошибка сохранения сигнала для {candle.symbol}: {e}")

    def _prepare_signal_row(self, candle: Candle, status: str, details: Optional[dict]) -> List[Any]:
        """Формирует строку для записи в CSV из данных сигнала."""
        row = [
            candle.symbol,
            datetime.fromtimestamp(candle.timestamp / 1000).strftime('%Y-%m-%d %H:%M:%S'),
            status,
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            candle.direction,
            f"{candle.long_prints:.2f}",
            f"{candle.short_prints:.2f}",
            f"{candle.HLdir:.4f}" if candle.HLdir is not None else '',
        ]

        if details and not details.get('insufficient_data'):
            # Используем .get() с 'value' и 'threshold' ключами, которые мы определили в SignalGenerator
            for check_name in ['lowVol', 'narrowRng', 'highNatr', 'growthOk']:
                check_details = details.get(check_name, {})
                is_ok = details.get(check_name, False)
                val_str = f"{check_details.get('value', 0):.8f}"
                thr_str = f"{check_details.get('threshold', 0):.8f}"
                row.extend([1 if is_ok else 0, val_str, thr_str])
            row.extend(['', '']) # insufficient_data, details
        elif details and details.get('insufficient_data'):
            row.extend([
                '', '', '', '', '', '', '', '', '', '', '', '', # Пустые значения для всех проверок
                1, # insufficient_data = True
                f"have {details['candles_have']}, need {details['candles_need']}"
            ])
        else:
            row.extend([''] * 14) # Пустые значения, если нет деталей

        return row

    def check_and_log_trouble(self, candle: Candle) -> bool:
        """Проверяет свечу на наличие нулей и логирует при необходимости."""
        if self.has_zero_in_ohlcv(candle):
            self.log_trouble(candle)
            return True
        return False

    def __del__(self):
        """Корректное закрытие всех файлов при уничтожении объекта."""
        try:
            if hasattr(self, 'passed_file') and self.passed_file:
                self.passed_file.close()
            if hasattr(self, 'failed_file') and self.failed_file:
                self.failed_file.close()
            
            # Закрываем все открытые ohlc файлы
            for file_handle in self.ohlc_files.values():
                file_handle.close()

        except Exception as e:
            logger.error(f"Ошибка при закрытии лог-файлов: {e}")
