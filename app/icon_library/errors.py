"""管理 API 错误体（PRD 13.5）。"""


class ApiError(Exception):
    """携带 PRD 13.5 错误体的业务/接口异常。"""

    def __init__(self, status_code, code, message, details=None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}
