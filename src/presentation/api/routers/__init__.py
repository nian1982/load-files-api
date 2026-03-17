from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends, UploadFile, File, Form
from typing import Optional, List
from datetime import datetime
import tempfile
import os

from src.application.dtos import (
    OperationResultDTO,
    UploadRequestDTO,
    DownloadRequestDTO,
    DeleteRequestDTO,
    CreateDirectoryRequestDTO,
    RenameRequestDTO,
    CopyRequestDTO,
    GetHashRequestDTO,
    TaskStatusDTO,
    AuditLogDTO,
    HealthCheckDTO
)
from src.domain.entities import OperationStatus, OperationType
from src.domain.services import SFTPService
from src.infrastructure.database import InMemoryAuditRepository
from src.infrastructure.websocket import websocket_manager
from src.presentation.api.dependencies import get_sftp_service, get_audit_repository

router = APIRouter()


@router.websocket("/ws/{client_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    client_id: str,
    task_id: Optional[str] = Query(None)
):
    await websocket_manager.connect_client(client_id, websocket, task_id)
    try:
        while True:
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        await websocket_manager.disconnect_client(client_id, websocket, task_id)


@router.post("/upload", response_model=OperationResultDTO)
async def upload_file_endpoint(
    file: UploadFile = File(...),
    remote_path: Optional[str] = Form(None),
    client_id: Optional[str] = Form(None),
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    from src.infrastructure.celery import celery_app
    
    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name
    
    file_name = file.filename
    destination = remote_path if remote_path else file_name
    
    task = celery_app.send_task(
        "sftp.upload",
        args=[tmp_path, destination],
        kwargs={"client_id": client_id, "file_name": file_name}
    )
    
    return OperationResultDTO(
        success=True,
        status=OperationStatus.PENDING,
        message=f"Upload task queued for {file_name}",
        operation="upload",
        timestamp=datetime.utcnow(),
        duration_seconds=0.0,
        additional_data={"task_id": task.id, "file_name": file_name}
    )


@router.post("/download", response_model=OperationResultDTO)
async def download_file_endpoint(
    request: DownloadRequestDTO,
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    from src.infrastructure.celery import celery_app
    
    task = celery_app.send_task(
        "sftp.download",
        args=[request.remote_path, request.local_path, request.client_id],
        kwargs={}
    )
    
    return OperationResultDTO(
        success=True,
        status=OperationStatus.PENDING,
        message="Download task queued",
        operation="download",
        timestamp=datetime.utcnow(),
        duration_seconds=0.0,
        additional_data={"task_id": task.id}
    )


@router.post("/delete", response_model=OperationResultDTO)
async def delete_file_endpoint(
    request: DeleteRequestDTO,
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    result = sftp_service.delete(request.remote_path)
    return OperationResultDTO(**result.__dict__)


@router.get("/list/{path:path}", response_model=OperationResultDTO)
async def list_directory_endpoint(
    path: str,
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    result = sftp_service.list_directory(path)
    return OperationResultDTO(**result.__dict__)


@router.get("/info/{path:path}", response_model=OperationResultDTO)
async def get_file_info_endpoint(
    path: str,
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    result = sftp_service.get_file_info(path)
    return OperationResultDTO(**result.__dict__)


@router.post("/mkdir", response_model=OperationResultDTO)
async def create_directory_endpoint(
    request: CreateDirectoryRequestDTO,
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    result = sftp_service.create_directory(request.remote_path)
    return OperationResultDTO(**result.__dict__)


@router.post("/rename", response_model=OperationResultDTO)
async def rename_file_endpoint(
    request: RenameRequestDTO,
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    result = sftp_service.rename(request.old_path, request.new_path)
    return OperationResultDTO(**result.__dict__)


@router.post("/copy", response_model=OperationResultDTO)
async def copy_file_endpoint(
    request: CopyRequestDTO,
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    result = sftp_service.copy(request.source_path, request.dest_path)
    return OperationResultDTO(**result.__dict__)


@router.post("/hash", response_model=OperationResultDTO)
async def get_file_hash_endpoint(
    request: GetHashRequestDTO,
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    result = sftp_service.get_file_hash(request.remote_path, request.algorithm)
    return OperationResultDTO(**result.__dict__)


@router.get("/disk-usage/{path:path}", response_model=OperationResultDTO)
async def get_disk_usage_endpoint(
    path: str = "/",
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    result = sftp_service.get_disk_usage(path)
    return OperationResultDTO(**result.__dict__)


@router.get("/test-connection", response_model=OperationResultDTO)
async def test_connection_endpoint(
    sftp_service: SFTPService = Depends(get_sftp_service)
):
    result = sftp_service.test_connection()
    return OperationResultDTO(**result.__dict__)


@router.get("/task/{task_id}")
async def get_task_result(task_id: str):
    from src.infrastructure.celery import celery_app
    
    task = celery_app.AsyncResult(task_id)
    
    if task.state == 'PENDING':
        return TaskStatusDTO(
            task_id=task_id,
            status="pending",
            message="Task is still processing"
        )
    elif task.state == 'SUCCESS':
        return TaskStatusDTO(
            task_id=task_id,
            status="success",
            message="Task completed",
            result=task.result
        )
    elif task.state == 'FAILURE':
        return TaskStatusDTO(
            task_id=task_id,
            status="failed",
            message=str(task.info)
        )
    else:
        return TaskStatusDTO(
            task_id=task_id,
            status=task.state.lower()
        )


@router.get("/audit-logs", response_model=List[AuditLogDTO])
async def get_audit_logs(
    operation: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(default=100, le=1000),
    audit_repo: InMemoryAuditRepository = Depends(get_audit_repository)
):
    logs = audit_repo.get_logs(operation, status, limit)
    return [AuditLogDTO(**log.__dict__) for log in logs]


@router.get("/health", response_model=HealthCheckDTO)
async def health_check():
    return HealthCheckDTO(status="healthy", service="sftp-api")
