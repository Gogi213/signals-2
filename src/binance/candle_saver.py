"""
Модуль для сохранения свечей в файлы.

Реализует периодическое сохранение свечей на диск с ротацией файлов.
"""

import os
import json
import logging
import threading
from datetime import datetime
from typing import Dict, List, Optional
from .candles import Candle

logger = logging.getLogger(__name__)


class CandleSaver:
    """
    Сохранение свечей в файлы.
    
    Периодически сохраняет свечи на диск и организует ротацию файлов.
    """
    
    def __init__(self, data_dir: str = "data/candles", save_interval: int = 60,
                 max_file_size_mb: int = 10):
        """
        Инициализация сохранителя свечей.
        
        Args:
            data_dir: Директория для сохранения файлов
            save_interval: Интервал сохранения в секундах
            max_file_size_mb: Максимальный размер файла в МБ
        """
        self.data_dir = data_dir
        self.save_interval = save_interval
        self.max_file_size_bytes = max_file_size_mb * 1024 * 1024
        self._running = False
        self._lock = threading.Lock()
        self._pending_candles: Dict[str, List[Candle]] = {}
        
        # Создаем директорию, если она не существует
        os.makedirs(self.data_dir, exist_ok=True)
        
        logger.info(f"CandleSaver инициализирован с директорией {data_dir}")
    
    def add_candle(self, candle: Candle):
        """
        Добавление свечи в очередь на сохранение.
        
        Args:
            candle: Свеча для сохранения
        """
        with self._lock:
            if candle.symbol not in self._pending_candles:
                self._pending_candles[candle.symbol] = []
            
            self._pending_candles[candle.symbol].append(candle)
            logger.debug(f"Добавлена свеча в очередь на сохранение: {candle.symbol}")
    
    def save_pending_candles(self) -> Dict[str, int]:
        """
        Сохранение всех ожидающих свечей.
        
        Returns:
            Словарь с количеством сохраненных свечей по символам
        """
        saved_counts = {}
        
        with self._lock:
            if not self._pending_candles:
                return saved_counts
            
            # Копируем данные для сохранения
            candles_to_save = self._pending_candles.copy()
            self._pending_candles.clear()
        
        # Сохраняем свечи по символам
        for symbol, candles in candles_to_save.items():
            if not candles:
                continue
            
            try:
                count = self._save_candles_to_file(symbol, candles)
                saved_counts[symbol] = count
            except Exception as e:
                logger.error(f"Ошибка при сохранении свечей для {symbol}: {e}")
        
        return saved_counts
    
    def _save_candles_to_file(self, symbol: str, candles: List[Candle]) -> int:
        """
        Сохранение свечей в файл.
        
        Args:
            symbol: Торговая пара
            candles: Список свечей для сохранения
            
        Returns:
            Количество сохраненных свечей
        """
        if not candles:
            return 0
        
        # Определяем имя файла
        date_str = datetime.now().strftime("%Y%m%d")
        filename = f"{symbol}_{date_str}.json"
        filepath = os.path.join(self.data_dir, filename)
        
        # Проверяем размер файла и при необходимости создаем новый
        if os.path.exists(filepath) and os.path.getsize(filepath) > self.max_file_size_bytes:
            # Добавляем временной суффикс к имени файла
            time_str = datetime.now().strftime("%H%M%S")
            filename = f"{symbol}_{date_str}_{time_str}.json"
            filepath = os.path.join(self.data_dir, filename)
        
        # Загружаем существующие данные, если файл существует
        existing_data = []
        if os.path.exists(filepath):
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"Ошибка при чтении существующего файла {filepath}: {e}")
                existing_data = []
        
        # Добавляем новые свечи
        new_data = [candle.to_dict() for candle in candles]
        combined_data = existing_data + new_data
        
        # Сортируем по временной метке
        combined_data.sort(key=lambda x: x['timestamp'])
        
        # Сохраняем данные с полной точностью
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(combined_data, f, indent=2, ensure_ascii=False)
        
        return len(candles)
    
    def start_auto_save(self):
        """Запуск автоматического сохранения."""
        if self._running:
            logger.warning("Автоматическое сохранение уже запущено")
            return
        
        self._running = True
        
        def auto_save_worker():
            while self._running:
                try:
                    self.save_pending_candles()
                    # Ждем указанный интервал
                    for _ in range(self.save_interval):
                        if not self._running:
                            break
                        threading.Event().wait(1)
                except Exception as e:
                    logger.error(f"Ошибка в автоматическом сохранении: {e}")
                    threading.Event().wait(5)  # Ждем 5 секунд при ошибке
        
        self._auto_save_thread = threading.Thread(target=auto_save_worker, daemon=True)
        self._auto_save_thread.start()
        logger.info(f"Запущено автоматическое сохранение с интервалом {self.save_interval} секунд")
    
    def stop_auto_save(self):
        """Остановка автоматического сохранения."""
        self._running = False
        if hasattr(self, '_auto_save_thread') and self._auto_save_thread.is_alive():
            self._auto_save_thread.join(timeout=5.0)
        
        # Сохраняем оставшиеся свечи
        self.save_pending_candles()
        logger.info("Автоматическое сохранение остановлено")
    
    def force_save(self) -> Dict[str, int]:
        """
        Принудительное сохранение всех ожидающих свечей.
        
        Returns:
            Словарь с количеством сохраненных свечей по символам
        """
        return self.save_pending_candles()
    
    def get_saved_files(self) -> List[str]:
        """
        Получение списка сохраненных файлов.
        
        Returns:
            Список путей к сохраненным файлам
        """
        if not os.path.exists(self.data_dir):
            return []
        
        files = []
        for filename in os.listdir(self.data_dir):
            if filename.endswith('.json'):
                filepath = os.path.join(self.data_dir, filename)
                files.append(filepath)
        
        return sorted(files)
    
    def load_candles_from_file(self, filepath: str, symbol: Optional[str] = None) -> List[Candle]:
        """
        Загрузка свечей из файла.
        
        Args:
            filepath: Путь к файлу
            symbol: Фильтр по символу (опционально)
            
        Returns:
            Список загруженных свечей
        """
        if not os.path.exists(filepath):
            logger.warning(f"Файл не существует: {filepath}")
            return []
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            candles = []
            for item in data:
                if symbol is None or item.get('symbol') == symbol:
                    candle = Candle.from_dict(item)
                    candles.append(candle)
            
            logger.info(f"Загружено {len(candles)} свечей из файла {filepath}")
            return candles
        except (json.JSONDecodeError, IOError, KeyError) as e:
            logger.error(f"Ошибка при загрузке свечей из файла {filepath}: {e}")
            return []