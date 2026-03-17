from abc import ABC, abstractmethod
from typing import Optional, List
from datetime import datetime
import uuid

from src.domain.entities import (
    FileMetadata, OperationResult, OperationStatus, 
    OperationType, AuditLog
)
from src.domain.repositories import ISFTPRepository, IAuditRepository


class SFTPService:
    def __init__(self, sftp_repository: ISFTPRepository, audit_repository: IAuditRepository):
        self._sftp = sftp_repository
        self._audit = audit_repository

    def _create_result(
        self,
        success: bool,
        status: OperationStatus,
        message: str,
        operation: OperationType,
        metadata: Optional[FileMetadata] = None,
        error_code: Optional[str] = None,
        additional_data: dict = None,
        start_time: datetime = None
    ) -> OperationResult:
        duration = (datetime.utcnow() - start_time).total_seconds() if start_time else 0.0
        return OperationResult(
            success=success,
            status=status,
            message=message,
            metadata=metadata,
            error_code=error_code,
            operation=operation.value,
            timestamp=datetime.utcnow(),
            duration_seconds=duration,
            additional_data=additional_data or {}
        )

    def _log_operation(
        self,
        operation: OperationType,
        status: OperationStatus,
        success: bool,
        message: str,
        file_path: Optional[str] = None,
        file_metadata: Optional[FileMetadata] = None,
        error_details: Optional[str] = None,
        additional_data: dict = None,
        start_time: datetime = None
    ) -> None:
        duration = (datetime.utcnow() - start_time).total_seconds() if start_time else 0.0
        log = AuditLog(
            id=str(uuid.uuid4()),
            operation=operation.value,
            status=status,
            success=success,
            message=message,
            file_path=file_path,
            file_name=file_metadata.name if file_metadata else None,
            file_size=file_metadata.size if file_metadata else None,
            timestamp=datetime.utcnow(),
            duration_seconds=duration,
            error_details=error_details,
            metadata=additional_data or {}
        )
        self._audit.add_log(log)

    def test_connection(self) -> OperationResult:
        start_time = datetime.utcnow()
        success = self._sftp.connect()
        
        if success:
            self._sftp.disconnect()
            result = self._create_result(
                success=True,
                status=OperationStatus.SUCCESS,
                message="Connection test successful",
                operation=OperationType.TEST_CONNECTION,
                start_time=start_time
            )
            self._log_operation(
                OperationType.TEST_CONNECTION, OperationStatus.SUCCESS, True,
                result.message, start_time=start_time
            )
        else:
            result = self._create_result(
                success=False,
                status=OperationStatus.FAILED,
                message="Connection test failed",
                operation=OperationType.TEST_CONNECTION,
                error_code="CONNECTION_FAILED",
                start_time=start_time
            )
            self._log_operation(
                OperationType.TEST_CONNECTION, OperationStatus.FAILED, False,
                result.message, error_details="Could not connect to SFTP server",
                start_time=start_time
            )
        
        return result

    def get_file_info(self, path: str) -> OperationResult:
        start_time = datetime.utcnow()
        
        if not self._sftp.connect():
            return self._create_result(
                success=False,
                status=OperationStatus.FAILED,
                message="Failed to connect to SFTP server",
                operation=OperationType.GET_FILE_INFO,
                error_code="CONNECTION_FAILED",
                start_time=start_time
            )
        
        try:
            metadata = self._sftp.get_file_info(path)
            
            if metadata:
                result = self._create_result(
                    success=True,
                    status=OperationStatus.SUCCESS,
                    message="File info retrieved successfully",
                    operation=OperationType.GET_FILE_INFO,
                    metadata=metadata,
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.GET_FILE_INFO, OperationStatus.SUCCESS, True,
                    result.message, path, metadata, start_time=start_time
                )
            else:
                result = self._create_result(
                    success=False,
                    status=OperationStatus.FAILED,
                    message="File not found",
                    operation=OperationType.GET_FILE_INFO,
                    error_code="NOT_FOUND",
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.GET_FILE_INFO, OperationStatus.FAILED, False,
                    result.message, path, start_time=start_time
                )
            
            return result
        finally:
            self._sftp.disconnect()

    def list_directory(self, path: str) -> OperationResult:
        start_time = datetime.utcnow()
        
        if not self._sftp.connect():
            return self._create_result(
                success=False,
                status=OperationStatus.FAILED,
                message="Failed to connect to SFTP server",
                operation=OperationType.LIST_DIRECTORY,
                error_code="CONNECTION_FAILED",
                start_time=start_time
            )
        
        try:
            files = self._sftp.list_directory(path)
            
            result = self._create_result(
                success=True,
                status=OperationStatus.SUCCESS,
                message=f"Found {len(files)} items",
                operation=OperationType.LIST_DIRECTORY,
                additional_data={"files": [f.__dict__ for f in files]},
                start_time=start_time
            )
            self._log_operation(
                OperationType.LIST_DIRECTORY, OperationStatus.SUCCESS, True,
                result.message, path, start_time=start_time,
                additional_data={"file_count": len(files)}
            )
            return result
        finally:
            self._sftp.disconnect()

    def create_directory(self, path: str) -> OperationResult:
        start_time = datetime.utcnow()
        
        if not self._sftp.connect():
            return self._create_result(
                success=False,
                status=OperationStatus.FAILED,
                message="Failed to connect to SFTP server",
                operation=OperationType.CREATE_DIRECTORY,
                error_code="CONNECTION_FAILED",
                start_time=start_time
            )
        
        try:
            success = self._sftp.create_directory(path)
            
            if success:
                metadata = self._sftp.get_file_info(path)
                result = self._create_result(
                    success=True,
                    status=OperationStatus.SUCCESS,
                    message="Directory created successfully",
                    operation=OperationType.CREATE_DIRECTORY,
                    metadata=metadata,
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.CREATE_DIRECTORY, OperationStatus.SUCCESS, True,
                    result.message, path, metadata, start_time=start_time
                )
            else:
                result = self._create_result(
                    success=False,
                    status=OperationStatus.FAILED,
                    message="Failed to create directory",
                    operation=OperationType.CREATE_DIRECTORY,
                    error_code="CREATE_FAILED",
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.CREATE_DIRECTORY, OperationStatus.FAILED, False,
                    result.message, path, start_time=start_time
                )
            
            return result
        finally:
            self._sftp.disconnect()

    def delete(self, path: str) -> OperationResult:
        start_time = datetime.utcnow()
        
        if not self._sftp.connect():
            return self._create_result(
                success=False,
                status=OperationStatus.FAILED,
                message="Failed to connect to SFTP server",
                operation=OperationType.DELETE,
                error_code="CONNECTION_FAILED",
                start_time=start_time
            )
        
        try:
            metadata = self._sftp.get_file_info(path)
            
            if metadata and metadata.is_directory:
                success = self._sftp.remove_directory(path)
            else:
                success = self._sftp.delete_file(path)
            
            if success:
                result = self._create_result(
                    success=True,
                    status=OperationStatus.SUCCESS,
                    message="Deleted successfully",
                    operation=OperationType.DELETE,
                    metadata=metadata,
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.DELETE, OperationStatus.SUCCESS, True,
                    result.message, path, metadata, start_time=start_time
                )
            else:
                result = self._create_result(
                    success=False,
                    status=OperationStatus.FAILED,
                    message="Failed to delete",
                    operation=OperationType.DELETE,
                    error_code="DELETE_FAILED",
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.DELETE, OperationStatus.FAILED, False,
                    result.message, path, start_time=start_time
                )
            
            return result
        finally:
            self._sftp.disconnect()

    def rename(self, old_path: str, new_path: str) -> OperationResult:
        start_time = datetime.utcnow()
        
        if not self._sftp.connect():
            return self._create_result(
                success=False,
                status=OperationStatus.FAILED,
                message="Failed to connect to SFTP server",
                operation=OperationType.RENAME,
                error_code="CONNECTION_FAILED",
                start_time=start_time
            )
        
        try:
            success = self._sftp.rename(old_path, new_path)
            
            if success:
                metadata = self._sftp.get_file_info(new_path)
                result = self._create_result(
                    success=True,
                    status=OperationStatus.SUCCESS,
                    message=f"Renamed from {old_path} to {new_path}",
                    operation=OperationType.RENAME,
                    metadata=metadata,
                    additional_data={"old_path": old_path, "new_path": new_path},
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.RENAME, OperationStatus.SUCCESS, True,
                    result.message, new_path, metadata, start_time=start_time,
                    additional_data={"old_path": old_path}
                )
            else:
                result = self._create_result(
                    success=False,
                    status=OperationStatus.FAILED,
                    message="Failed to rename",
                    operation=OperationType.RENAME,
                    error_code="RENAME_FAILED",
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.RENAME, OperationStatus.FAILED, False,
                    result.message, old_path, start_time=start_time
                )
            
            return result
        finally:
            self._sftp.disconnect()

    def copy(self, source_path: str, dest_path: str) -> OperationResult:
        start_time = datetime.utcnow()
        
        if not self._sftp.connect():
            return self._create_result(
                success=False,
                status=OperationStatus.FAILED,
                message="Failed to connect to SFTP server",
                operation=OperationType.COPY,
                error_code="CONNECTION_FAILED",
                start_time=start_time
            )
        
        try:
            success = self._sftp.copy_file(source_path, dest_path)
            
            if success:
                metadata = self._sftp.get_file_info(dest_path)
                result = self._create_result(
                    success=True,
                    status=OperationStatus.SUCCESS,
                    message=f"Copied from {source_path} to {dest_path}",
                    operation=OperationType.COPY,
                    metadata=metadata,
                    additional_data={"source_path": source_path, "dest_path": dest_path},
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.COPY, OperationStatus.SUCCESS, True,
                    result.message, dest_path, metadata, start_time=start_time,
                    additional_data={"source_path": source_path}
                )
            else:
                result = self._create_result(
                    success=False,
                    status=OperationStatus.FAILED,
                    message="Failed to copy",
                    operation=OperationType.COPY,
                    error_code="COPY_FAILED",
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.COPY, OperationStatus.FAILED, False,
                    result.message, source_path, start_time=start_time
                )
            
            return result
        finally:
            self._sftp.disconnect()

    def get_file_hash(self, path: str, algorithm: str = "sha256") -> OperationResult:
        start_time = datetime.utcnow()
        
        if not self._sftp.connect():
            return self._create_result(
                success=False,
                status=OperationStatus.FAILED,
                message="Failed to connect to SFTP server",
                operation=OperationType.GET_FILE_HASH,
                error_code="CONNECTION_FAILED",
                start_time=start_time
            )
        
        try:
            file_hash = self._sftp.get_file_hash(path, algorithm)
            
            if file_hash:
                result = self._create_result(
                    success=True,
                    status=OperationStatus.SUCCESS,
                    message=f"Hash calculated successfully ({algorithm})",
                    operation=OperationType.GET_FILE_HASH,
                    additional_data={"hash": file_hash, "algorithm": algorithm},
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.GET_FILE_HASH, OperationStatus.SUCCESS, True,
                    result.message, path, start_time=start_time,
                    additional_data={"algorithm": algorithm}
                )
            else:
                result = self._create_result(
                    success=False,
                    status=OperationStatus.FAILED,
                    message="Failed to calculate hash",
                    operation=OperationType.GET_FILE_HASH,
                    error_code="HASH_FAILED",
                    start_time=start_time
                )
                self._log_operation(
                    OperationType.GET_FILE_HASH, OperationStatus.FAILED, False,
                    result.message, path, start_time=start_time
                )
            
            return result
        finally:
            self._sftp.disconnect()

    def get_disk_usage(self, path: str = "/") -> OperationResult:
        start_time = datetime.utcnow()
        
        if not self._sftp.connect():
            return self._create_result(
                success=False,
                status=OperationStatus.FAILED,
                message="Failed to connect to SFTP server",
                operation=OperationType.GET_DISK_USAGE,
                error_code="CONNECTION_FAILED",
                start_time=start_time
            )
        
        try:
            usage = self._sftp.get_disk_usage(path)
            
            result = self._create_result(
                success=True,
                status=OperationStatus.SUCCESS,
                message="Disk usage calculated successfully",
                operation=OperationType.GET_DISK_USAGE,
                additional_data=usage,
                start_time=start_time
            )
            self._log_operation(
                OperationType.GET_DISK_USAGE, OperationStatus.SUCCESS, True,
                result.message, path, start_time=start_time, additional_data=usage
            )
            return result
        finally:
            self._sftp.disconnect()

    def get_audit_logs(
        self,
        operation: Optional[OperationType] = None,
        status: Optional[OperationStatus] = None,
        limit: int = 100
    ) -> List[AuditLog]:
        return self._audit.get_logs(
            operation=operation.value if operation else None,
            status=status.value if status else None,
            limit=limit
        )
