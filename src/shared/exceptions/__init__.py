from fastapi import HTTPException, status


class SFTPException(Exception):
    def __init__(self, message: str, code: str = "SFTP_ERROR"):
        self.message = message
        self.code = code
        super().__init__(self.message)


class ConnectionFailedException(SFTPException):
    def __init__(self, message: str = "Failed to connect to SFTP server"):
        super().__init__(message, "CONNECTION_FAILED")


class FileNotFoundException(SFTPException):
    def __init__(self, path: str):
        super().__init__(f"File not found: {path}", "NOT_FOUND")


class OperationFailedException(SFTPException):
    def __init__(self, operation: str, message: str):
        super().__init__(f"{operation} failed: {message}", "OPERATION_FAILED")


class AuthenticationFailedException(SFTPException):
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, "AUTH_FAILED")


def raise_http_exception(exception: SFTPException):
    status_map = {
        "CONNECTION_FAILED": status.HTTP_503_SERVICE_UNAVAILABLE,
        "NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "OPERATION_FAILED": status.HTTP_400_BAD_REQUEST,
        "AUTH_FAILED": status.HTTP_401_UNAUTHORIZED,
    }
    status_code = status_map.get(exception.code, status.HTTP_500_INTERNAL_SERVER_ERROR)
    raise HTTPException(status_code=status_code, detail=exception.message)
