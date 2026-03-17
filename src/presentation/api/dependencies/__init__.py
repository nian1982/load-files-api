from functools import lru_cache

from src.infrastructure.sftp import SFTPRepository
from src.infrastructure.database import InMemoryAuditRepository
from src.infrastructure.websocket import websocket_manager
from src.domain.services import SFTPService


class ServiceContainer:
    def __init__(self):
        self._sftp_repository: SFTPRepository = None
        self._audit_repository: InMemoryAuditRepository = None
        self._sftp_service: SFTPService = None
    
    @property
    def sftp_repository(self) -> SFTPRepository:
        if self._sftp_repository is None:
            self._sftp_repository = SFTPRepository()
        return self._sftp_repository
    
    @property
    def audit_repository(self) -> InMemoryAuditRepository:
        if self._audit_repository is None:
            self._audit_repository = InMemoryAuditRepository()
        return self._audit_repository
    
    @property
    def sftp_service(self) -> SFTPService:
        if self._sftp_service is None:
            self._sftp_service = SFTPService(
                self.sftp_repository,
                self.audit_repository
            )
        return self._sftp_service


container = ServiceContainer()


def get_sftp_service() -> SFTPService:
    return container.sftp_service


def get_audit_repository() -> InMemoryAuditRepository:
    return container.audit_repository
