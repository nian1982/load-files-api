from pydantic_settings import BaseSettings
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    sftp_host: str = "localhost"
    sftp_port: int
    sftp_username: str = ""
    sftp_password: str = ""
    sftp_root_path: str = "/"
    
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/0"
    
    websocket_host: str = "0.0.0.0"
    websocket_port: int = 8000
    
    log_level: str = "INFO"
    
    max_file_size: int = 1073741824
    # chunk_size: int = 32768 # 32kb
    # chunk_size: int = 65536 # 64kb
    chunk_size: int = 32768 # 256KB  
    connection_timeout: int = 30
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
