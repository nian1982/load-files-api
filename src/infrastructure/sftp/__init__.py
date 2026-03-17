import os
import logging
import paramiko
from datetime import datetime
from typing import Optional, List
from stat import S_ISDIR, S_ISLNK

from src.domain.entities import FileMetadata
from src.domain.repositories import ISFTPRepository
from src.shared.config import settings

logger = logging.getLogger(__name__)


class SFTPRepository(ISFTPRepository):
    def __init__(self):
        self._client = None
        self._sftp = None
        self._connected = False
    
    @property
    def sftp(self):
        return self._sftp
    
    def connect(self) -> bool:
        try:
            self._client = paramiko.SSHClient()
            self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self._client.connect(
                hostname=settings.sftp_host,
                port=settings.sftp_port,
                username=settings.sftp_username,
                password=settings.sftp_password,
                timeout=settings.connection_timeout
            )
            self._sftp = self._client.open_sftp()
            self._connected = True
            logger.info(f"Connected to SFTP server {settings.sftp_host}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to SFTP: {e}")
            self._connected = False
            return False
    
    def disconnect(self) -> None:
        if self._sftp:
            self._sftp.close()
        if self._client:
            self._client.close()
        self._connected = False
        logger.info("Disconnected from SFTP server")
    
    def is_connected(self) -> bool:
        return self._connected
    
    def _get_metadata(self, path: str) -> Optional[FileMetadata]:
        try:
            stat = self._sftp.stat(path)
            return FileMetadata(
                name=os.path.basename(path),
                path=path,
                size=stat.st_size,
                permissions=oct(stat.st_mode),
                modified_time=datetime.fromtimestamp(stat.st_mtime),
                is_directory=S_ISDIR(stat.st_mode),
                is_link=S_ISLNK(stat.st_mode)
            )
        except Exception as e:
            logger.error(f"Failed to get metadata for {path}: {e}")
            return None
    
    def list_directory(self, path: str) -> List[FileMetadata]:
        results = []
        try:
            for item in self._sftp.listdir_iter(path):
                full_path = os.path.join(path, item.filename)
                metadata = self._get_metadata(full_path)
                if metadata:
                    results.append(metadata)
        except Exception as e:
            logger.error(f"Failed to list directory {path}: {e}")
        return results
    
    def get_file_info(self, path: str) -> Optional[FileMetadata]:
        if self.exists(path):
            return self._get_metadata(path)
        return None
    
    def exists(self, path: str) -> bool:
        try:
            self._sftp.stat(path)
            return True
        except IOError:
            return False
    
    def is_directory(self, path: str) -> bool:
        try:
            stat = self._sftp.stat(path)
            return S_ISDIR(stat.st_mode)
        except Exception:
            return False
    
    def create_directory(self, path: str) -> bool:
        try:
            self._sftp.mkdir(path)
            logger.info(f"Created directory: {path}")
            return True
        except Exception as e:
            logger.error(f"Failed to create directory {path}: {e}")
            return False
    
    def remove_directory(self, path: str) -> bool:
        try:
            self._sftp.rmdir(path)
            logger.info(f"Removed directory: {path}")
            return True
        except Exception as e:
            logger.error(f"Failed to remove directory {path}: {e}")
            return False
    
    def delete_file(self, path: str) -> bool:
        try:
            self._sftp.remove(path)
            logger.info(f"Deleted file: {path}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete file {path}: {e}")
            return False
    
    def rename(self, old_path: str, new_path: str) -> bool:
        try:
            self._sftp.rename(old_path, new_path)
            logger.info(f"Renamed {old_path} to {new_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to rename {old_path} to {new_path}: {e}")
            return False
    
    def copy_file(self, source_path: str, dest_path: str) -> bool:
        try:
            with self._sftp.open(source_path, 'rb') as src:
                with self._sftp.open(dest_path, 'wb') as dst:
                    dst.write(src.read())
            logger.info(f"Copied {source_path} to {dest_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to copy {source_path} to {dest_path}: {e}")
            return False
    
    def get_file_content(self, path: str) -> Optional[bytes]:
        try:
            with self._sftp.open(path, 'rb') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to read file {path}: {e}")
            return None
    
    def write_file_content(self, path: str, content: bytes) -> bool:
        try:
            with self._sftp.open(path, 'wb') as f:
                f.write(content)
            logger.info(f"Wrote content to {path}")
            return True
        except Exception as e:
            logger.error(f"Failed to write to {path}: {e}")
            return False
    
    def get_file_hash(self, path: str, algorithm: str = "sha256") -> Optional[str]:
        import hashlib
        try:
            hash_obj = hashlib.new(algorithm)
            with self._sftp.open(path, 'rb') as f:
                while chunk := f.read(settings.chunk_size):
                    hash_obj.update(chunk)
            return hash_obj.hexdigest()
        except Exception as e:
            logger.error(f"Failed to hash file {path}: {e}")
            return None
    
    def get_disk_usage(self, path: str = "/") -> dict:
        total_size = 0
        file_count = 0
        dir_count = 0
        
        try:
            for item in self._sftp.listdir_iter(path):
                full_path = os.path.join(path, item.filename)
                try:
                    stat = self._sftp.stat(full_path)
                    if S_ISDIR(stat.st_mode):
                        dir_count += 1
                        sub_result = self.get_disk_usage(full_path)
                        total_size += sub_result['total_size']
                        file_count += sub_result['file_count']
                        dir_count += sub_result['directory_count']
                    else:
                        total_size += stat.st_size
                        file_count += 1
                except Exception:
                    continue
        except Exception as e:
            logger.error(f"Failed to get disk usage for {path}: {e}")
        
        return {
            'total_size': total_size,
            'file_count': file_count,
            'directory_count': dir_count
        }
