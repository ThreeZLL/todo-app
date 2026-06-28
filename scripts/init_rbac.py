"""RBAC 权限初始化脚本。

执行数据库建表 SQL 后运行此脚本，初始化预置权限和默认角色。
使用方法：python -m scripts.init_rbac
"""

import asyncio
import sys

from sqlalchemy import select

from backend.core.database import AsyncSessionLocal
# 导入所有模型，确保 SQLAlchemy 关系映射正确配置
from backend.models.organization import Organization  # noqa: F401
from backend.models.permission import Permission
from backend.models.role import Role, role_permissions, user_roles
from backend.models.user import User  # noqa: F401

# 预置权限定义：(name, code, type, parent_code, sort_order)
PERMISSIONS = [
    ("待办事项", "todo:view", "menu", None, 1),
    ("添加任务", "todo:add", "button", "todo:view", 1),
    ("编辑任务", "todo:edit", "button", "todo:view", 2),
    ("删除任务", "todo:delete", "button", "todo:view", 3),
    ("周报", "weekly:view", "menu", None, 2),
    ("PDF转换", "pdf:view", "menu", None, 3),
    ("用户管理", "user:manage", "menu", None, 4),
    ("创建用户", "user:create", "button", "user:manage", 1),
    ("重置密码", "user:reset_password", "button", "user:manage", 2),
    ("分配角色", "user:assign_role", "button", "user:manage", 3),
    ("机构管理", "org:manage", "menu", None, 5),
    ("角色管理", "role:manage", "menu", None, 6),
    ("分配权限", "role:assign_permission", "button", "role:manage", 1),
]

# 默认角色：(name, code, description, sort_order, permission_codes)
DEFAULT_ROLES = [
    ("管理员", "admin", "系统管理员，拥有全部权限", 1, None),  # None = 全部权限
    ("普通用户", "user", "普通用户，仅可查看待办事项和周报", 2, [
        "todo:view", "todo:add", "todo:edit", "todo:delete",
        "weekly:view", "pdf:view",
    ]),
]


async def init_permissions(db) -> dict[str, int]:
    """初始化权限表，返回 code -> id 映射。

    Args:
        db: 异步数据库会话。

    Returns:
        权限编码到 ID 的映射字典。
    """
    # 检查是否已初始化
    result = await db.execute(select(Permission).limit(1))
    if result.scalar_one_or_none() is not None:
        print("[INFO] 权限表已有数据，跳过初始化")
        result = await db.execute(select(Permission))
        return {p.code: p.id for p in result.scalars().all()}

    # 按顺序创建权限（先创建无父级的，再创建有父级的）
    code_to_id: dict[str, int] = {}
    for name, code, perm_type, parent_code, sort_order in PERMISSIONS:
        parent_id = code_to_id.get(parent_code) if parent_code else None
        perm = Permission(
            name=name,
            code=code,
            type=perm_type,
            parent_id=parent_id,
            sort_order=sort_order,
        )
        db.add(perm)
        await db.flush()
        code_to_id[code] = perm.id
        print(f"  [+] 权限: {code} ({name})")

    return code_to_id


async def init_roles(db, perm_map: dict[str, int]) -> None:
    """初始化默认角色并分配权限。

    Args:
        db: 异步数据库会话。
        perm_map: 权限编码到 ID 的映射。
    """
    for name, code, description, sort_order, perm_codes in DEFAULT_ROLES:
        # 检查角色是否已存在
        result = await db.execute(select(Role).where(Role.code == code))
        role = result.scalar_one_or_none()

        if role is None:
            role = Role(
                name=name,
                code=code,
                description=description,
                sort_order=sort_order,
            )
            db.add(role)
            await db.flush()
            print(f"  [+] 角色: {code} ({name})")
        else:
            print(f"  [=] 角色已存在: {code} ({name})")

        # 分配权限
        if perm_codes is None:
            # 全部权限
            perm_ids = list(perm_map.values())
        else:
            perm_ids = [perm_map[c] for c in perm_codes if c in perm_map]

        # 清除旧关联
        await db.execute(
            role_permissions.delete().where(role_permissions.c.role_id == role.id)
        )
        # 插入新关联
        if perm_ids:
            await db.execute(
                role_permissions.insert(),
                [{"role_id": role.id, "permission_id": pid} for pid in perm_ids],
            )
        await db.flush()
        print(f"      分配 {len(perm_ids)} 个权限")


async def assign_admin_role(db) -> None:
    """为 admin 用户分配管理员角色。"""
    result = await db.execute(select(User).where(User.username == "admin"))
    admin_user = result.scalar_one_or_none()
    if admin_user is None:
        print("[WARN] 未找到 admin 用户，跳过角色分配")
        return

    result = await db.execute(select(Role).where(Role.code == "admin"))
    admin_role = result.scalar_one_or_none()
    if admin_role is None:
        print("[WARN] 未找到 admin 角色，跳过角色分配")
        return

    # 检查是否已分配
    result = await db.execute(
        select(user_roles).where(
            user_roles.c.user_id == admin_user.id,
            user_roles.c.role_id == admin_role.id,
        )
    )
    if result.first() is not None:
        print("[INFO] admin 用户已分配管理员角色，跳过")
        return

    await db.execute(
        user_roles.insert(),
        {"user_id": admin_user.id, "role_id": admin_role.id},
    )
    await db.flush()
    print(f"  [+] 为 admin 用户分配管理员角色")


async def main() -> None:
    """初始化 RBAC 权限数据。"""
    print("=" * 50)
    print("RBAC 权限初始化脚本")
    print("=" * 50)

    async with AsyncSessionLocal() as db:
        try:
            print("\n[1/3] 初始化权限...")
            perm_map = await init_permissions(db)

            print("\n[2/3] 初始化角色...")
            await init_roles(db, perm_map)

            print("\n[3/3] 分配管理员角色...")
            await assign_admin_role(db)

            await db.commit()
            print("\n[DONE] RBAC 初始化完成!")

        except Exception as e:
            await db.rollback()
            print(f"\n[ERROR] 初始化失败: {e}", file=sys.stderr)
            raise


if __name__ == "__main__":
    asyncio.run(main())
