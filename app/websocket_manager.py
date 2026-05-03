import json
from typing import Dict, Set, Any, Optional
from fastapi import WebSocket
from app.models import TaskStatus


class ConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self._listeners: Dict[str, Set[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, task_id: Optional[str] = None):
        await websocket.accept()
        self.active_connections.add(websocket)
        if task_id:
            if task_id not in self._listeners:
                self._listeners[task_id] = set()
            self._listeners[task_id].add(websocket)
    
    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        for task_id, listeners in self._listeners.items():
            listeners.discard(websocket)
    
    async def broadcast(self, message: Dict[str, Any]):
        disconnected = set()
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.add(connection)
        
        for conn in disconnected:
            self.disconnect(conn)
    
    async def send_to_task_listeners(self, task_id: str, message: Dict[str, Any]):
        if task_id not in self._listeners:
            return
        
        listeners = self._listeners[task_id]
        disconnected = set()
        
        for connection in listeners:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.add(connection)
        
        for conn in disconnected:
            self.disconnect(conn)


manager = ConnectionManager()


async def send_task_update(
    task_id: str,
    batch_id: str,
    status: TaskStatus,
    model: Optional[str] = None,
    progress: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
    result: Optional[Dict[str, Any]] = None,
):
    message = {
        "type": "task_update",
        "task_id": task_id,
        "batch_id": batch_id,
        "status": status.value,
    }
    
    if model:
        message["model"] = model
    if progress:
        message["progress"] = progress
    if error:
        message["error"] = error
    if result:
        message["result"] = result
    
    await manager.broadcast(message)


async def send_batch_update(
    batch_id: str,
    status: TaskStatus,
    total_tasks: Optional[int] = None,
    completed_tasks: Optional[int] = None,
    stats: Optional[Dict[str, Any]] = None,
):
    message = {
        "type": "batch_update",
        "batch_id": batch_id,
        "status": status.value,
    }
    
    if total_tasks is not None:
        message["total_tasks"] = total_tasks
    if completed_tasks is not None:
        message["completed_tasks"] = completed_tasks
    if stats:
        message["stats"] = stats
    
    await manager.broadcast(message)
