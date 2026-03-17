from datetime import datetime
from enum import Enum
from typing import Optional
from dataclasses import dataclass, field


class OperationStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class OperationType(str, Enum):
    UPLOAD = "upload"
    DOWNLOAD = "download"
    DELETE = "delete"
    LIST_DIRECTORY = "list_directory"
    GET_FILE_INFO = "get_file_info"
    CREATE_DIRECTORY = "create_directory"
    RENAME = "rename"
    COPY = "copy"
    GET_FILE_HASH = "get_file_hash"
    GET_DISK_USAGE = "get_disk_usage"
    TEST_CONNECTION = "test_connection"


@dataclass
class FileMetadata:
    name: str
    path: str
    size: int
    permissions: str
    modified_time: datetime
    is_directory: bool
    is_link: bool


@dataclass
class OperationResult:
    success: bool
    status: OperationStatus
    message: str
    metadata: Optional[FileMetadata] = None
    error_code: Optional[str] = None
    operation: str = ""
    timestamp: datetime = field(default_factory=datetime.utcnow)
    duration_seconds: float = 0.0
    additional_data: dict = field(default_factory=dict)


@dataclass
class ProgressUpdate:
    task_id: str
    operation: OperationType
    progress: float
    status: OperationStatus
    message: str
    bytes_transferred: int = 0
    total_bytes: int = 0
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AuditLog:
    id: str
    operation: str
    status: OperationStatus
    success: bool
    message: str
    file_path: Optional[str] = None
    file_name: Optional[str] = None
    file_size: Optional[int] = None
    user: Optional[str] = None
    ip_address: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    duration_seconds: float = 0.0
    error_details: Optional[str] = None
    metadata: dict = field(default_factory=dict)
