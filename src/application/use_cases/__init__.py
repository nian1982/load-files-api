from typing import Optional
from datetime import datetime

from src.domain.entities import OperationResult, OperationType, OperationStatus
from src.domain.services import SFTPService
from src.domain.repositories import IProgressNotifier


class TestConnectionUseCase:
    def __init__(self, sftp_service: SFTPService):
        self._service = sftp_service
    
    def execute(self) -> OperationResult:
        return self._service.test_connection()


class GetFileInfoUseCase:
    def __init__(self, sftp_service: SFTPService):
        self._service = sftp_service
    
    def execute(self, path: str) -> OperationResult:
        return self._service.get_file_info(path)


class ListDirectoryUseCase:
    def __init__(self, sftp_service: SFTPService):
        self._service = sftp_service
    
    def execute(self, path: str) -> OperationResult:
        return self._service.list_directory(path)


class CreateDirectoryUseCase:
    def __init__(self, sftp_service: SFTPService):
        self._service = sftp_service
    
    def execute(self, path: str) -> OperationResult:
        return self._service.create_directory(path)


class DeleteUseCase:
    def __init__(self, sftp_service: SFTPService):
        self._service = sftp_service
    
    def execute(self, path: str) -> OperationResult:
        return self._service.delete(path)


class RenameUseCase:
    def __init__(self, sftp_service: SFTPService):
        self._service = sftp_service
    
    def execute(self, old_path: str, new_path: str) -> OperationResult:
        return self._service.rename(old_path, new_path)


class CopyUseCase:
    def __init__(self, sftp_service: SFTPService):
        self._service = sftp_service
    
    def execute(self, source_path: str, dest_path: str) -> OperationResult:
        return self._service.copy(source_path, dest_path)


class GetFileHashUseCase:
    def __init__(self, sftp_service: SFTPService):
        self._service = sftp_service
    
    def execute(self, path: str, algorithm: str = "sha256") -> OperationResult:
        return self._service.get_file_hash(path, algorithm)


class GetDiskUsageUseCase:
    def __init__(self, sftp_service: SFTPService):
        self._service = sftp_service
    
    def execute(self, path: str = "/") -> OperationResult:
        return self._service.get_disk_usage(path)


class GetAuditLogsUseCase:
    def __init__(self, sftp_service: SFTPService):
        self._service = sftp_service
    
    def execute(
        self,
        operation: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100
    ):
        from src.domain.entities import OperationType, OperationStatus
        
        op_type = OperationType(operation) if operation else None
        op_status = OperationStatus(status) if status else None
        
        return self._service.get_audit_logs(op_type, op_status, limit)


class UploadFileUseCase:
    def __init__(
        self,
        sftp_service: SFTPService,
        progress_notifier: Optional[IProgressNotifier] = None
    ):
        self._service = sftp_service
        self._progress_notifier = progress_notifier
    
    async def execute(
        self,
        local_path: str,
        remote_path: str,
        task_id: str,
        client_id: Optional[str] = None
    ) -> OperationResult:
        from src.shared.config import settings
        import os
        
        start_time = datetime.utcnow()
        
        if self._progress_notifier:
            await self._progress_notifier.send_progress({
                "task_id": task_id,
                "operation": OperationType.UPLOAD.value,
                "progress": 0,
                "status": OperationStatus.IN_PROGRESS.value,
                "message": "Starting upload...",
                "bytes_transferred": 0,
                "total_bytes": 0,
                "timestamp": datetime.utcnow().isoformat()
            })
        
        if not self._service._sftp.connect():
            result = OperationResult(
                success=False,
                status=OperationStatus.FAILED,
                message="Failed to connect to SFTP server",
                operation=OperationType.UPLOAD.value,
                error_code="CONNECTION_FAILED",
                timestamp=datetime.utcnow(),
                duration_seconds=0.0
            )
            if self._progress_notifier:
                await self._progress_notifier.send_progress({
                    "task_id": task_id,
                    "operation": OperationType.UPLOAD.value,
                    "progress": 0,
                    "status": OperationStatus.FAILED.value,
                    "message": result.message,
                    "bytes_transferred": 0,
                    "total_bytes": 0,
                    "timestamp": datetime.utcnow().isoformat()
                })
            return result
        
        try:
            file_size = os.path.getsize(local_path)
            
            if self._progress_notifier:
                await self._progress_notifier.send_progress({
                    "task_id": task_id,
                    "operation": OperationType.UPLOAD.value,
                    "progress": 5,
                    "status": OperationStatus.IN_PROGRESS.value,
                    "message": "Uploading file...",
                    "bytes_transferred": 0,
                    "total_bytes": file_size,
                    "timestamp": datetime.utcnow().isoformat()
                })
            
            bytes_transferred = 0
            with open(local_path, 'rb') as local_file:
                with self._service._sftp.sftp.open(remote_path, 'wb') as remote_file:
                    while chunk := local_file.read(settings.chunk_size):
                        remote_file.write(chunk)
                        bytes_transferred += len(chunk)
                        progress = min(95, 5 + (bytes_transferred / file_size) * 90)
                        if self._progress_notifier:
                            await self._progress_notifier.send_progress({
                                "task_id": task_id,
                                "operation": OperationType.UPLOAD.value,
                                "progress": progress,
                                "status": OperationStatus.IN_PROGRESS.value,
                                "message": "Uploading...",
                                "bytes_transferred": bytes_transferred,
                                "total_bytes": file_size,
                                "timestamp": datetime.utcnow().isoformat()
                            })
            
            metadata = self._service._sftp.get_file_info(remote_path)
            
            result = OperationResult(
                success=True,
                status=OperationStatus.SUCCESS,
                message="File uploaded successfully",
                metadata=metadata,
                operation=OperationType.UPLOAD.value,
                timestamp=datetime.utcnow(),
                duration_seconds=(datetime.utcnow() - start_time).total_seconds()
            )
            
            if self._progress_notifier:
                await self._progress_notifier.send_progress({
                    "task_id": task_id,
                    "operation": OperationType.UPLOAD.value,
                    "progress": 100,
                    "status": OperationStatus.SUCCESS.value,
                    "message": "Upload completed",
                    "bytes_transferred": file_size,
                    "total_bytes": file_size,
                    "timestamp": datetime.utcnow().isoformat()
                })
            
            return result
        except Exception as e:
            result = OperationResult(
                success=False,
                status=OperationStatus.FAILED,
                message=f"Upload failed: {str(e)}",
                operation=OperationType.UPLOAD.value,
                error_code="UPLOAD_FAILED",
                timestamp=datetime.utcnow(),
                duration_seconds=(datetime.utcnow() - start_time).total_seconds()
            )
            if self._progress_notifier:
                await self._progress_notifier.send_progress({
                    "task_id": task_id,
                    "operation": OperationType.UPLOAD.value,
                    "progress": 0,
                    "status": OperationStatus.FAILED.value,
                    "message": result.message,
                    "bytes_transferred": 0,
                    "total_bytes": 0,
                    "timestamp": datetime.utcnow().isoformat()
                })
            return result
        finally:
            self._service._sftp.disconnect()


class DownloadFileUseCase:
    def __init__(
        self,
        sftp_service: SFTPService,
        progress_notifier: Optional[IProgressNotifier] = None
    ):
        self._service = sftp_service
        self._progress_notifier = progress_notifier
    
    async def execute(
        self,
        remote_path: str,
        local_path: str,
        task_id: str,
        client_id: Optional[str] = None
    ) -> OperationResult:
        from src.shared.config import settings
        
        start_time = datetime.utcnow()
        
        if self._progress_notifier:
            await self._progress_notifier.send_progress({
                "task_id": task_id,
                "operation": OperationType.DOWNLOAD.value,
                "progress": 0,
                "status": OperationStatus.IN_PROGRESS.value,
                "message": "Starting download...",
                "bytes_transferred": 0,
                "total_bytes": 0,
                "timestamp": datetime.utcnow().isoformat()
            })
        
        if not self._service._sftp.connect():
            result = OperationResult(
                success=False,
                status=OperationStatus.FAILED,
                message="Failed to connect to SFTP server",
                operation=OperationType.DOWNLOAD.value,
                error_code="CONNECTION_FAILED",
                timestamp=datetime.utcnow(),
                duration_seconds=0.0
            )
            if self._progress_notifier:
                await self._progress_notifier.send_progress({
                    "task_id": task_id,
                    "operation": OperationType.DOWNLOAD.value,
                    "progress": 0,
                    "status": OperationStatus.FAILED.value,
                    "message": result.message,
                    "bytes_transferred": 0,
                    "total_bytes": 0,
                    "timestamp": datetime.utcnow().isoformat()
                })
            return result
        
        try:
            metadata = self._service._sftp.get_file_info(remote_path)
            if not metadata:
                result = OperationResult(
                    success=False,
                    status=OperationStatus.FAILED,
                    message="File not found on server",
                    operation=OperationType.DOWNLOAD.value,
                    error_code="NOT_FOUND",
                    timestamp=datetime.utcnow(),
                    duration_seconds=0.0
                )
                return result
            
            file_size = metadata.size
            
            if self._progress_notifier:
                await self._progress_notifier.send_progress({
                    "task_id": task_id,
                    "operation": OperationType.DOWNLOAD.value,
                    "progress": 5,
                    "status": OperationStatus.IN_PROGRESS.value,
                    "message": "Downloading file...",
                    "bytes_transferred": 0,
                    "total_bytes": file_size,
                    "timestamp": datetime.utcnow().isoformat()
                })
            
            with self._service._sftp.sftp.open(remote_path, 'rb') as remote_file:
                with open(local_path, 'wb') as local_file:
                    bytes_transferred = 0
                    while chunk := remote_file.read(settings.chunk_size):
                        local_file.write(chunk)
                        bytes_transferred += len(chunk)
                        progress = min(95, 5 + (bytes_transferred / file_size) * 90)
                        if self._progress_notifier:
                            await self._progress_notifier.send_progress({
                                "task_id": task_id,
                                "operation": OperationType.DOWNLOAD.value,
                                "progress": progress,
                                "status": OperationStatus.IN_PROGRESS.value,
                                "message": "Downloading...",
                                "bytes_transferred": bytes_transferred,
                                "total_bytes": file_size,
                                "timestamp": datetime.utcnow().isoformat()
                            })
            
            result = OperationResult(
                success=True,
                status=OperationStatus.SUCCESS,
                message="File downloaded successfully",
                metadata=metadata,
                operation=OperationType.DOWNLOAD.value,
                timestamp=datetime.utcnow(),
                duration_seconds=(datetime.utcnow() - start_time).total_seconds()
            )
            
            if self._progress_notifier:
                await self._progress_notifier.send_progress({
                    "task_id": task_id,
                    "operation": OperationType.DOWNLOAD.value,
                    "progress": 100,
                    "status": OperationStatus.SUCCESS.value,
                    "message": "Download completed",
                    "bytes_transferred": file_size,
                    "total_bytes": file_size,
                    "timestamp": datetime.utcnow().isoformat()
                })
            
            return result
        except Exception as e:
            result = OperationResult(
                success=False,
                status=OperationStatus.FAILED,
                message=f"Download failed: {str(e)}",
                operation=OperationType.DOWNLOAD.value,
                error_code="DOWNLOAD_FAILED",
                timestamp=datetime.utcnow(),
                duration_seconds=(datetime.utcnow() - start_time).total_seconds()
            )
            if self._progress_notifier:
                await self._progress_notifier.send_progress({
                    "task_id": task_id,
                    "operation": OperationType.DOWNLOAD.value,
                    "progress": 0,
                    "status": OperationStatus.FAILED.value,
                    "message": result.message,
                    "bytes_transferred": 0,
                    "total_bytes": 0,
                    "timestamp": datetime.utcnow().isoformat()
                })
            return result
        finally:
            self._service._sftp.disconnect()
