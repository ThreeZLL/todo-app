"""创建初始管理员账号的命令行脚本。

使用方式：
    python create_admin.py
    然后按提示输入用户名和密码。
"""

import asyncio
import getpass
import sys

from backend.core.database import AsyncSessionLocal
from backend.core.security import hash_password
from backend.crud import user as user_crud


async def create_admin() -> None:
    """交互式创建管理员账号。"""
    username = input("请输入管理员用户名: ").strip()
    if not username or len(username) < 2:
        print("错误：用户名至少 2 个字符")
        sys.exit(1)

    password = getpass.getpass("请输入密码: ")
    if not password or len(password) < 6:
        print("错误：密码至少 6 个字符")
        sys.exit(1)

    password_confirm = getpass.getpass("请再次输入密码: ")
    if password != password_confirm:
        print("错误：两次输入的密码不一致")
        sys.exit(1)

    async with AsyncSessionLocal() as db:
        # 检查用户名是否已存在
        existing = await user_crud.get_user_by_username(db, username)
        if existing is not None:
            print(f"错误：用户名 '{username}' 已存在")
            sys.exit(1)

        # 创建管理员用户
        user = await user_crud.create_user(
            db,
            username=username,
            password_hash=hash_password(password),
            is_admin=True,
        )
        await db.commit()
        print(f"\n管理员账号创建成功！")
        print(f"  用户名: {user.username}")
        print(f"  ID: {user.id}")
        print(f"  管理员: {user.is_admin}")


if __name__ == "__main__":
    asyncio.run(create_admin())
