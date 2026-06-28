"""自定义业务异常模块。"""


class VersionConflictError(Exception):
    """乐观锁版本冲突异常。

    当客户端持有的版本号与数据库当前版本号不一致时抛出，
    表示该记录已被其他用户修改。

    Attributes:
        current: 数据库中的最新 ORM 对象，用于返回给前端刷新。
        message: 人类可读的冲突说明。
    """

    def __init__(self, current, message: str) -> None:
        super().__init__(message)
        self.current = current
        self.message = message
