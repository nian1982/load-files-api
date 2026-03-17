import json
import logging
import asyncio
from typing import Dict, Set, Optional
from fastapi import WebSocket
import redis.asyncio as redis

from src.domain.repositories import IProgressNotifier
from src.shared.config import settings

logger = logging.getLogger(__name__)


class WebSocketManager(IProgressNotifier):
    def __init__(self):
        self._active_connections: Dict[str, Set[WebSocket]] = {}
        self._task_connections: Dict[str, Set[WebSocket]] = {}
        self._redis: Optional[redis.Redis] = None
        self._pubsub_task: Optional[asyncio.Task] = None
        self._channel = "sftp_progress"
    
    async def _get_redis(self) -> redis.Redis:
        if self._redis is None:
            self._redis = redis.from_url(settings.celery_broker_url)
        return self._redis
    
    async def start_redis_listener(self):
        if self._pubsub_task is not None:
            return
        
        async def listen():
            try:
                redis_client = await self._get_redis()
                pubsub = redis_client.pubsub()
                await pubsub.subscribe(self._channel)
                logger.info(f"Redis subscriber started on channel: {self._channel}")
                
                async for message in pubsub.listen():
                    if message["type"] == "message":
                        try:
                            data = json.loads(message["data"])
                            logger.info(f"Received progress from Redis: {data.get('task_id')} - {data.get('progress')}%")
                            await self._send_to_websockets(data)
                        except Exception as e:
                            logger.error(f"Error processing Redis message: {e}")
            except Exception as e:
                logger.error(f"Redis listener error: {e}")
        
        self._pubsub_task = asyncio.create_task(listen())
    
    async def _send_to_websockets(self, update: dict):
        task_id = update.get("task_id")
        client_id = update.get("client_id")
        
        logger.info(f"Sending to websockets - task_id: {task_id}, client_id: {client_id}")
        logger.info(f"Active connections: {list(self._active_connections.keys())}")
        logger.info(f"Task connections: {list(self._task_connections.keys())}")
        
        if task_id and task_id in self._task_connections:
            logger.info(f"Sending to task {task_id} connections: {len(self._task_connections[task_id])}")
            disconnected = set()
            for connection in self._task_connections[task_id]:
                try:
                    await connection.send_json(update)
                    logger.info(f"Sent to task connection {task_id}")
                except Exception as e:
                    logger.error(f"Error sending to task {task_id}: {e}")
                    disconnected.add(connection)
            for conn in disconnected:
                self._task_connections[task_id].discard(conn)
        
        if client_id and client_id in self._active_connections:
            logger.info(f"Sending to client {client_id} connections: {len(self._active_connections[client_id])}")
            disconnected = set()
            for connection in self._active_connections[client_id]:
                try:
                    await connection.send_json(update)
                    logger.info(f"Sent to client connection {client_id}")
                except Exception as e:
                    logger.error(f"Error sending to client {client_id}: {e}")
                    disconnected.add(connection)
            for conn in disconnected:
                self._active_connections[client_id].discard(conn)
    
    async def connect_client(
        self,
        client_id: str,
        websocket: WebSocket,
        task_id: Optional[str] = None
    ) -> None:
        await websocket.accept()
        
        if client_id not in self._active_connections:
            self._active_connections[client_id] = set()
        self._active_connections[client_id].add(websocket)
        
        if task_id:
            if task_id not in self._task_connections:
                self._task_connections[task_id] = set()
            self._task_connections[task_id].add(websocket)
        
        if self._pubsub_task is None:
            await self.start_redis_listener()
        
        logger.info(f"WebSocket client connected: {client_id}, task: {task_id}")
    
    async def disconnect_client(
        self,
        client_id: str,
        websocket: WebSocket,
        task_id: Optional[str] = None
    ) -> None:
        if client_id in self._active_connections:
            self._active_connections[client_id].discard(websocket)
            if not self._active_connections[client_id]:
                del self._active_connections[client_id]
        
        if task_id and task_id in self._task_connections:
            self._task_connections[task_id].discard(websocket)
            if not self._task_connections[task_id]:
                del self._task_connections[task_id]
        
        logger.info(f"WebSocket client disconnected: {client_id}")
    
    async def send_progress(self, update: dict) -> None:
        try:
            redis_client = await self._get_redis()
            await redis_client.publish(self._channel, json.dumps(update))
            logger.info(f"Published progress to Redis: {update.get('task_id')} - {update.get('progress')}%")
        except Exception as e:
            logger.error(f"Error publishing to Redis: {e}")
    
    async def broadcast(self, message: dict) -> None:
        for client_id, connections in self._active_connections.items():
            for connection in connections:
                try:
                    await connection.send_json(message)
                except Exception as e:
                    logger.error(f"Error broadcasting to {client_id}: {e}")


websocket_manager = WebSocketManager()
