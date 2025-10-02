"""
Binance WebSocket клиент для сбора данных с фьючерсного рынка.
Следует принципам из code-expert.md: минимальные зависимости, простота, читаемость.
"""

import websocket
import json
import threading
import time
from typing import Dict, List, Callable, Optional
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BinanceWebSocketClient:
    """Простой клиент для Binance WebSocket API."""
    
    def __init__(self):
        self.ws = None
        self.is_connected = False
        self.callbacks: Dict[str, Callable] = {}
        self.threads: List[threading.Thread] = []
        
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
        """Запускает WebSocket соединение."""
        if self.ws:
            self.ws.run_forever()
    
    def subscribe_to_trades(self, symbols: List[str]) -> None:
        """Подписывается на trades для указанных символов."""
        if not self.ws:
            logger.error("WebSocket не инициализирован")
            return
            
        streams = [f"{symbol.lower()}@trade" for symbol in symbols]
        subscribe_msg = {
            "method": "SUBSCRIBE",
            "params": streams,
            "id": int(time.time() * 1000)
        }
        
        self.ws.send(json.dumps(subscribe_msg))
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
            data = json.loads(message)
            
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
                
        except json.JSONDecodeError as e:
            logger.error(f"Ошибка декодирования JSON: {e}")
        except Exception as e:
            logger.error(f"Ошибка обработки сообщения: {e}")
    
    def _on_error(self, ws, error) -> None:
        """Обрабатывает ошибки WebSocket."""
        logger.error(f"Ошибка WebSocket: {error}")
        logger.warning("Потеря соединения с Binance WebSocket, попытка переподключения...")
    
    def _on_close(self, ws, close_status_code, close_msg) -> None:
        """Обрабатывает закрытие соединения."""
        logger.warning(f"WebSocket соединение закрыто. Код: {close_status_code}, сообщение: {close_msg}")
        self.is_connected = False
    
    def _on_open(self, ws) -> None:
        """Обрабатывает открытие соединения."""
        logger.info("WebSocket соединение установлено")
        self.is_connected = True
    
    def close(self) -> None:
        """Закрывает WebSocket соединение."""
        if self.ws:
            self.ws.close()
        
        # Ожидание завершения потоков
        for thread in self.threads:
            if thread.is_alive():
                thread.join(timeout=1)
                
        self.is_connected = False
        logger.info("WebSocket клиент закрыт")