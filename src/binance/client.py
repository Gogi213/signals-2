"""
Binance WebSocket клиент для сбора данных с фьючерсного рынка.
Следует принципам из code-expert.md: минимальные зависимости, простота, читаемость.
"""

import websocket
import orjson  # Быстрый JSON парсинг (3-5x быстрее стандартного)
import threading
import time
from typing import Dict, List, Callable, Optional
import logging
from pathlib import Path
from datetime import datetime

# Настройка основного логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Настройка отдельного логгера для WebSocket событий
ws_events_logger = logging.getLogger('websocket_events')
ws_events_logger.setLevel(logging.INFO)

# Создаем директорию для логов
log_dir = Path("data/logs")
log_dir.mkdir(parents=True, exist_ok=True)

# Handler для записи в файл
ws_file_handler = logging.FileHandler(log_dir / "websocket_events.log", mode='a')
ws_file_handler.setFormatter(logging.Formatter('%(asctime)s - %(message)s'))
ws_events_logger.addHandler(ws_file_handler)
ws_events_logger.propagate = False  # Не дублировать в консоль


class BinanceWebSocketClient:
    """Простой клиент для Binance WebSocket API."""
    
    def __init__(self):
        self.ws = None
        self.is_connected = False
        self.callbacks: Dict[str, Callable] = {}
        self.threads: List[threading.Thread] = []
        self.subscribed_symbols: List[str] = []  # Для восстановления подписок
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 10
        self.should_reconnect = True
        
    def add_callback(self, stream: str, callback: Callable) -> None:
        """Добавляет callback для определенного потока данных."""
        self.callbacks[stream] = callback
        
    def connect(self) -> bool:
        """Подключается к Binance WebSocket."""
        try:
            self.ws = websocket.WebSocketApp(
                "wss://fstream.binance.com/ws",
                on_message=self._on_message,
                on_error=self._on_error,
                on_close=self._on_close,
                on_open=self._on_open
            )
            
            # Запуск WebSocket в отдельном потоке
            ws_thread = threading.Thread(target=self._run_websocket)
            ws_thread.daemon = True
            ws_thread.start()
            self.threads.append(ws_thread)
            
            # Ожидание подключения
            timeout = 10
            start_time = time.time()
            while not self.is_connected and (time.time() - start_time) < timeout:
                time.sleep(0.1)
                
            return self.is_connected
        except Exception as e:
            logger.error(f"Ошибка подключения к WebSocket: {e}")
            return False
    
    def _run_websocket(self) -> None:
        """Запускает WebSocket соединение с keepalive."""
        if self.ws:
            # Binance требует pong в течение 10 минут после ping (сервер шлет каждые 3 мин)
            # Отправляем свои ping каждые 60 сек для гарантии активности соединения
            self.ws.run_forever(
                ping_interval=60,  # отправляем ping каждые 60 сек
                ping_timeout=10    # таймаут ожидания pong
            )
    
    def subscribe_to_trades(self, symbols: List[str]) -> None:
        """Подписывается на trades для указанных символов."""
        if not self.ws:
            logger.error("WebSocket не инициализирован")
            return

        # Сохраняем символы для восстановления при reconnect
        self.subscribed_symbols = symbols

        streams = [f"{symbol.lower()}@trade" for symbol in symbols]
        subscribe_msg = {
            "method": "SUBSCRIBE",
            "params": streams,
            "id": int(time.time() * 1000)
        }

        self.ws.send(orjson.dumps(subscribe_msg).decode('utf-8'))
        logger.info(f"Подписка на trades для {len(symbols)} символов")
    
    def get_exchange_info(self) -> Optional[Dict]:
        """Получает информацию об бирже через REST API."""
        import requests
        try:
            url = "https://fapi.binance.com/fapi/v1/exchangeInfo"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Ошибка получения exchange info: {e}")
            return None
    
    def get_24hr_ticker(self) -> Optional[List[Dict]]:
        """Получает 24-часовую статистику по всем символам."""
        import requests
        try:
            url = "https://fapi.binance.com/fapi/v1/ticker/24hr"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Ошибка получения 24hr ticker: {e}")
            return None
    
    def _on_message(self, ws, message: str) -> None:
        """Обрабатывает входящие сообщения."""
        try:
            data = orjson.loads(message)
            
            # Определение типа потока и вызов соответствующего callback
            if 'stream' in data:
                # Комбинированный поток
                stream = data['stream']
                if '@trade' in stream and 'trade' in self.callbacks:
                    self.callbacks['trade'](data)
            elif 'e' in data and data['e'] == 'trade':
                # Прямой trade поток
                if 'trade' in self.callbacks:
                    # Оборачиваем в формат совместимый с обработчиком
                    wrapped_data = {'data': data, 'stream': f"{data['s'].lower()}@trade"}
                    self.callbacks['trade'](wrapped_data)
            elif 'result' in data:
                # Ответ на подписку
                logger.info(f"Подписка подтверждена: {data}")
            else:
                logger.debug(f"Получено сообщение: {data}")
                
        except orjson.JSONDecodeError as e:
            logger.error(f"Ошибка декодирования JSON: {e}")
        except Exception as e:
            logger.error(f"Ошибка обработки сообщения: {e}")
    
    def _reconnect(self) -> None:
        """Автоматическое переподключение с exponential backoff."""
        if not self.should_reconnect:
            logger.info("Reconnect отключен, пропускаем переподключение")
            return

        while self.reconnect_attempts < self.max_reconnect_attempts:
            self.reconnect_attempts += 1

            # Exponential backoff: 1, 2, 4, 8, 16... секунд (макс 60)
            delay = min(2 ** (self.reconnect_attempts - 1), 60)

            logger.info(f"Попытка переподключения {self.reconnect_attempts}/{self.max_reconnect_attempts} через {delay}с...")
            ws_events_logger.info(f"RECONNECT_ATTEMPT: {self.reconnect_attempts}/{self.max_reconnect_attempts}, delay={delay}s")

            time.sleep(delay)

            try:
                # Создаем новое WebSocket соединение
                self.ws = websocket.WebSocketApp(
                    "wss://fstream.binance.com/ws",
                    on_message=self._on_message,
                    on_error=self._on_error,
                    on_close=self._on_close,
                    on_open=self._on_open
                )

                # Запуск в новом потоке
                ws_thread = threading.Thread(target=self._run_websocket)
                ws_thread.daemon = True
                ws_thread.start()
                self.threads.append(ws_thread)

                # Ждем подключения
                timeout = 10
                start_time = time.time()
                while not self.is_connected and (time.time() - start_time) < timeout:
                    time.sleep(0.1)

                if self.is_connected:
                    logger.info(f"✅ Переподключение успешно (попытка {self.reconnect_attempts})")
                    ws_events_logger.info(f"RECONNECTED: attempts={self.reconnect_attempts}")

                    # Сбрасываем счетчик после успешного подключения
                    self.reconnect_attempts = 0

                    # Восстанавливаем подписки
                    if self.subscribed_symbols:
                        logger.info(f"Восстановление подписок для {len(self.subscribed_symbols)} символов...")
                        self.subscribe_to_trades(self.subscribed_symbols)

                    return
                else:
                    logger.warning(f"Не удалось подключиться (попытка {self.reconnect_attempts})")

            except Exception as e:
                logger.error(f"Ошибка при переподключении: {e}")

        logger.error(f"❌ Исчерпаны попытки переподключения ({self.max_reconnect_attempts})")
        ws_events_logger.error(f"RECONNECT_FAILED: max_attempts={self.max_reconnect_attempts} exceeded")

    def _on_error(self, ws, error) -> None:
        """Обрабатывает ошибки WebSocket."""
        logger.error(f"Ошибка WebSocket: {error}")
        ws_events_logger.error(f"ERROR: {error}")

        # Не запускаем reconnect здесь - он запустится из _on_close

    def _on_close(self, ws, close_status_code, close_msg) -> None:
        """Обрабатывает закрытие соединения."""
        logger.warning(f"WebSocket соединение закрыто. Код: {close_status_code}, сообщение: {close_msg}")
        self.is_connected = False
        ws_events_logger.warning(f"DISCONNECTED: code={close_status_code}, msg={close_msg}")

        # Автоматическое переподключение
        if self.should_reconnect:
            logger.info("Запуск автоматического переподключения...")
            # Запускаем reconnect в отдельном потоке чтобы не блокировать
            reconnect_thread = threading.Thread(target=self._reconnect)
            reconnect_thread.daemon = True
            reconnect_thread.start()

    def _on_open(self, ws) -> None:
        """Обрабатывает открытие соединения."""
        logger.info("WebSocket соединение установлено")
        self.is_connected = True

        # Логируем в отдельный файл
        ws_events_logger.info("CONNECTED")
    
    def close(self) -> None:
        """Закрывает WebSocket соединение."""
        # Отключаем автоматический reconnect при ручном закрытии
        self.should_reconnect = False

        if self.ws:
            self.ws.close()

        # Ожидание завершения потоков
        for thread in self.threads:
            if thread.is_alive():
                thread.join(timeout=1)

        self.is_connected = False
        logger.info("WebSocket клиент закрыт")
        ws_events_logger.info("CLOSED (manual)")