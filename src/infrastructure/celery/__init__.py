import os
import logging
from datetime import datetime
from celery import Celery

from src.shared.config import settings

logger = logging.getLogger(__name__)

celery_app = Celery(
    "sftp_tasks",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1
)


def get_full_remote_path(path: str) -> str:
    root = settings.sftp_root_path.rstrip('/')
    path = path.lstrip('/')
    return f"{root}/{path}"


@celery_app.task(bind=True, name="sftp.upload")
def upload_file_task(self, local_path: str, remote_path: str = None, client_id: str = None, file_name: str = None):
    from src.infrastructure.sftp import SFTPRepository
    from src.infrastructure.database import InMemoryAuditRepository
    from src.domain.services import SFTPService
    from src.infrastructure.websocket import websocket_manager
    from src.domain.entities import OperationStatus, OperationType
    
    task_id = self.request.id
    start_time = datetime.utcnow()
    
    if not remote_path:
        remote_path = file_name or "uploaded_file"
    
    full_remote_path = get_full_remote_path(remote_path)
    logger.info(f"Upload path: {full_remote_path}")
    
    sftp_repo = SFTPRepository()
    audit_repo = InMemoryAuditRepository()
    sftp_service = SFTPService(sftp_repo, audit_repo)
    
    def log_progress(progress: float, status: OperationStatus, message: str, bytes_transferred: int = 0, total_bytes: int = 0):
        percent = f"{progress:.1f}%"
        transferred = f"{bytes_transferred:,}" if bytes_transferred else "0"
        total = f"{total_bytes:,}" if total_bytes else "0"
        logger.info(f"[UPLOAD] {percent} | {transferred}/{total} bytes | {message}")
    
    async def send_progress(progress: float, status: OperationStatus, message: str, bytes_transferred: int = 0, total_bytes: int = 0):
        log_progress(progress, status, message, bytes_transferred, total_bytes)
        await websocket_manager.send_progress({
            "task_id": task_id,
            "client_id": client_id,
            "operation": OperationType.UPLOAD.value,
            "progress": progress,
            "status": status.value,
            "message": message,
            "bytes_transferred": bytes_transferred,
            "total_bytes": total_bytes,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    import asyncio
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        loop.run_until_complete(send_progress(0, OperationStatus.IN_PROGRESS, "Starting upload..."))
        
        if not sftp_repo.connect():
            loop.run_until_complete(send_progress(0, OperationStatus.FAILED, "Failed to connect to SFTP"))
            return {"success": False, "message": "Connection failed"}
        
        file_size = os.path.getsize(local_path)
        loop.run_until_complete(send_progress(5, OperationStatus.IN_PROGRESS, "Uploading...", 0, file_size))
        
        bytes_transferred = 0
        with open(local_path, 'rb') as lf:
            with sftp_repo.sftp.open(full_remote_path, 'wb') as rf:
                while chunk := lf.read(settings.chunk_size):
                    rf.write(chunk)
                    bytes_transferred += len(chunk)
                    progress = min(95, 5 + (bytes_transferred / file_size) * 90)
                    loop.run_until_complete(send_progress(progress, OperationStatus.IN_PROGRESS, "Uploading...", bytes_transferred, file_size))
        
        metadata = sftp_repo.get_file_info(full_remote_path)
        sftp_repo.disconnect()
        
        loop.run_until_complete(send_progress(100, OperationStatus.SUCCESS, "Upload completed", file_size, file_size))
        
        duration = (datetime.utcnow() - start_time).total_seconds()
        
        return {
            "success": True,
            "status": "success",
            "message": "File uploaded successfully",
            "metadata": metadata.__dict__ if metadata else None,
            "operation": "upload",
            "duration_seconds": duration
        }
        
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        loop.run_until_complete(send_progress(0, OperationStatus.FAILED, f"Upload failed: {str(e)}"))
        return {"success": False, "status": "failed", "message": str(e), "metadata": None, "operation": "upload"}
    finally:
        loop.close()


@celery_app.task(bind=True, name="sftp.download")
def download_file_task(self, remote_path: str, local_path: str, client_id: str = None):
    from src.infrastructure.sftp import SFTPRepository
    from src.infrastructure.database import InMemoryAuditRepository
    from src.domain.services import SFTPService
    from src.infrastructure.websocket import websocket_manager
    from src.domain.entities import OperationStatus, OperationType
    
    task_id = self.request.id
    start_time = datetime.utcnow()
    
    full_remote_path = get_full_remote_path(remote_path)
    logger.info(f"Download path: {full_remote_path}")
    
    sftp_repo = SFTPRepository()
    audit_repo = InMemoryAuditRepository()
    sftp_service = SFTPService(sftp_repo, audit_repo)
    
    def log_progress(progress: float, status: OperationStatus, message: str, bytes_transferred: int = 0, total_bytes: int = 0):
        percent = f"{progress:.1f}%"
        transferred = f"{bytes_transferred:,}" if bytes_transferred else "0"
        total = f"{total_bytes:,}" if total_bytes else "0"
        logger.info(f"[DOWNLOAD] {percent} | {transferred}/{total} bytes | {message}")
    
    async def send_progress(progress: float, status: OperationStatus, message: str, bytes_transferred: int = 0, total_bytes: int = 0):
        log_progress(progress, status, message, bytes_transferred, total_bytes)
        await websocket_manager.send_progress({
            "task_id": task_id,
            "client_id": client_id,
            "operation": OperationType.DOWNLOAD.value,
            "progress": progress,
            "status": status.value,
            "message": message,
            "bytes_transferred": bytes_transferred,
            "total_bytes": total_bytes,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    import asyncio
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        loop.run_until_complete(send_progress(0, OperationStatus.IN_PROGRESS, "Starting download..."))
        
        if not sftp_repo.connect():
            loop.run_until_complete(send_progress(0, OperationStatus.FAILED, "Failed to connect to SFTP"))
            return {"success": False, "status": "failed", "message": "Connection failed", "metadata": None, "operation": "download"}
        
        metadata = sftp_repo.get_file_info(full_remote_path)
        if not metadata:
            loop.run_until_complete(send_progress(0, OperationStatus.FAILED, "File not found"))
            return {"success": False, "status": "failed", "message": "File not found", "metadata": None, "operation": "download"}
        
        file_size = metadata.size
        loop.run_until_complete(send_progress(5, OperationStatus.IN_PROGRESS, "Downloading...", 0, file_size))
        
        with sftp_repo.sftp.open(full_remote_path, 'rb') as rf:
            with open(local_path, 'wb') as lf:
                bytes_transferred = 0
                while chunk := rf.read(settings.chunk_size):
                    lf.write(chunk)
                    bytes_transferred += len(chunk)
                    progress = min(95, 5 + (bytes_transferred / file_size) * 90)
                    loop.run_until_complete(send_progress(progress, OperationStatus.IN_PROGRESS, "Downloading...", bytes_transferred, file_size))
        
        sftp_repo.disconnect()
        loop.run_until_complete(send_progress(100, OperationStatus.SUCCESS, "Download completed", file_size, file_size))
        
        duration = (datetime.utcnow() - start_time).total_seconds()
        
        return {
            "success": True,
            "status": "success",
            "message": "File downloaded successfully",
            "metadata": metadata.__dict__ if metadata else None,
            "operation": "download",
            "duration_seconds": duration
        }
        
    except Exception as e:
        logger.error(f"Download failed: {e}")
        loop.run_until_complete(send_progress(0, OperationStatus.FAILED, f"Download failed: {str(e)}"))
        return {"success": False, "status": "failed", "message": str(e), "metadata": None, "operation": "download"}
    finally:
        loop.close()
