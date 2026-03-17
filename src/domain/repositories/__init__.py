from abc import ABC, abstractmethod
from typing import Optional, List
from src.domain.entities import FileMetadata, AuditLog, OperationType


class ISFTPRepository(ABC):
    @abstractmethod
    def connect(self) -> bool:
        pass

    @abstractmethod
    def disconnect(self) -> None:
        pass

    @abstractmethod
    def is_connected(self) -> bool:
        pass

    @abstractmethod
    def list_directory(self, path: str) -> List[FileMetadata]:
        pass

    @abstractmethod
    def get_file_info(self, path: str) -> Optional[FileMetadata]:
        pass

    @abstractmethod
    def exists(self, path: str) -> bool:
        pass

    @abstractmethod
    def is_directory(self, path: str) -> bool:
        pass

    @abstractmethod
    def create_directory(self, path: str) -> bool:
        pass

    @abstractmethod
    def remove_directory(self, path: str) -> bool:
        pass

    @abstractmethod
    def delete_file(self, path: str) -> bool:
        pass

    @abstractmethod
    def rename(self, old_path: str, new_path: str) -> bool:
        pass

    @abstractmethod
    def copy_file(self, source_path: str, dest_path: str) -> bool:
        pass

    @abstractmethod
    def get_file_content(self, path: str) -> Optional[bytes]:
        pass

    @abstractmethod
    def write_file_content(self, path: str, content: bytes) -> bool:
        pass

    @abstractmethod
    def get_file_hash(self, path: str, algorithm: str) -> Optional[str]:
        pass

    @abstractmethod
    def get_disk_usage(self, path: str) -> dict:
        pass


class IAuditRepository(ABC):
    @abstractmethod
    def add_log(self, log: AuditLog) -> None:
        pass

    @abstractmethod
    def get_logs(
        self,
        operation: Optional[OperationType] = None,
        status: Optional[str] = None,
        limit: int = 100
    ) -> List[AuditLog]:
        pass

    @abstractmethod
    def get_log_by_id(self, log_id: str) -> Optional[AuditLog]:
        pass


class IProgressNotifier(ABC):
    @abstractmethod
    async def send_progress(self, update: dict) -> None:
        pass

    @abstractmethod
    async def connect_client(self, client_id: str, websocket, task_id: Optional[str] = None) -> None:
        pass

    @abstractmethod
    async def disconnect_client(self, client_id: str, websocket, task_id: Optional[str] = None) -> None:
        pass
