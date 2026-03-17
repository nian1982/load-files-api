import uuid
from typing import Optional, List
from datetime import datetime

from src.domain.entities import AuditLog
from src.domain.repositories import IAuditRepository


class InMemoryAuditRepository(IAuditRepository):
    def __init__(self):
        self._logs: List[AuditLog] = []
    
    def add_log(self, log: AuditLog) -> None:
        self._logs.append(log)
    
    def get_logs(
        self,
        operation: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100
    ) -> List[AuditLog]:
        logs = self._logs
        
        if operation:
            logs = [l for l in logs if l.operation == operation]
        if status:
            logs = [l for l in logs if l.status.value == status]
        
        return logs[-limit:]
    
    def get_log_by_id(self, log_id: str) -> Optional[AuditLog]:
        for log in self._logs:
            if log.id == log_id:
                return log
        return None
    
    def clear_logs(self) -> None:
        self._logs.clear()
