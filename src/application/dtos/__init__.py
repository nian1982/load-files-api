from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime
from src.domain.entities import OperationStatus


class FileMetadataDTO(BaseModel):
    name: str
    path: str
    size: int
    permissions: str
    modified_time: datetime
    is_directory: bool
    is_link: bool
    
    class Config:
        from_attributes = True


class OperationResultDTO(BaseModel):
    success: bool
    status: OperationStatus
    message: str
    metadata: Optional[FileMetadataDTO] = None
    error_code: Optional[str] = None
    operation: str
    timestamp: datetime
    duration_seconds: float
    additional_data: dict = Field(default_factory=dict)
    
    class Config:
        from_attributes = True


class ProgressUpdateDTO(BaseModel):
    task_id: str
    operation: str
    progress: float
    status: OperationStatus
    message: str
    bytes_transferred: int = 0
    total_bytes: int = 0
    timestamp: datetime
    
    class Config:
        from_attributes = True


class AuditLogDTO(BaseModel):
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
    timestamp: datetime
    duration_seconds: float
    error_details: Optional[str] = None
    metadata: dict = Field(default_factory=dict)
    
    class Config:
        from_attributes = True


class UploadRequestDTO(BaseModel):
    remote_path: Optional[str] = None
    client_id: Optional[str] = None


class DownloadRequestDTO(BaseModel):
    remote_path: str
    local_path: str
    client_id: Optional[str] = None


class DeleteRequestDTO(BaseModel):
    remote_path: str
    client_id: Optional[str] = None


class CreateDirectoryRequestDTO(BaseModel):
    remote_path: str
    client_id: Optional[str] = None


class RenameRequestDTO(BaseModel):
    old_path: str
    new_path: str
    client_id: Optional[str] = None


class CopyRequestDTO(BaseModel):
    source_path: str
    dest_path: str
    client_id: Optional[str] = None


class GetHashRequestDTO(BaseModel):
    remote_path: str
    algorithm: str = "sha256"
    client_id: Optional[str] = None


class TaskStatusDTO(BaseModel):
    task_id: str
    status: str
    message: Optional[str] = None
    result: Optional[dict] = None


class HealthCheckDTO(BaseModel):
    status: str
    service: str
    version: str = "1.0.0"
