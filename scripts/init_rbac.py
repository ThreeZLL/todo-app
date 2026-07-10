"""RBAC 权限初始化脚本。

执行数据库建表 SQL 后运行此脚本，初始化预置权限和默认角色。
使用方法：python -m scripts.init_rbac
"""

import asyncio
import sys

from sqlalchemy import select

from backend.core.database import AsyncSessionLocal
from backend.models.digital_project import (  # noqa: F401
    ConstructionUnit,
    DigitalProject,
    DigitalProjectAttachment,
    DigitalProjectOutcome,
    DigitalProjectOutcomeAttachment,
    ProjectProgressType,
)
from backend.models.organization import Organization  # noqa: F401
from backend.models.permission import Permission
from backend.models.role import Role, role_permissions, user_roles
from backend.models.user import User  # noqa: F401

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
    ("数据字典", "dictionary:manage", "menu", None, 7),
    ("工作类型管理", "work_type:manage", "button", "dictionary:manage", 1),
    ("数字化转型工作", "digital_project:view", "menu", None, 8),
    ("新建项目", "digital_project:create", "button", "digital_project:view", 1),
    ("编辑项目", "digital_project:update", "button", "digital_project:view", 2),
    ("删除项目", "digital_project:delete", "button", "digital_project:view", 3),
    ("项目排序", "digital_project:sort", "button", "digital_project:view", 4),
    ("项目附件", "digital_project:attachment", "button", "digital_project:view", 5),
    ("项目建设成效", "digital_project_outcome:view", "menu", "digital_project:view", 6),
    ("新建建设成效", "digital_project_outcome:create", "button", "digital_project_outcome:view", 1),
    ("编辑建设成效", "digital_project_outcome:update", "button", "digital_project_outcome:view", 2),
    ("删除建设成效", "digital_project_outcome:delete", "button", "digital_project_outcome:view", 3),
    ("建设成效排序", "digital_project_outcome:sort", "button", "digital_project_outcome:view", 4),
    ("建设成效附件", "digital_project_outcome:attachment", "button", "digital_project_outcome:view", 5),
]

DEFAULT_ROLES = [
    ("管理员", "admin", "系统管理员，拥有全部权限", 1, None),
    ("普通用户", "user", "普通用户，可查看和维护基础业务", 2, [
        "todo:view", "todo:add", "todo:edit", "todo:delete",
        "weekly:view", "pdf:view",
        "digital_project:view", "digital_project_outcome:view",
    ]),
]


async def init_permissions(db) -> dict[str, int]:
    """初始化权限表，返回 code -> id 映射。"""
    result = await db.execute(select(Permission).limit(1))
    if result.scalar_one_or_none() is not None:
        print("[INFO] 权限表已有数据，跳过初始化")
        result = await db.execute(select(Permission))
        return {p.code: p.id for p in result.scalars().all()}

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
    """初始化默认角色并分配权限。"""
    for name, code, description, sort_order, perm_codes in DEFAULT_ROLES:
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

        if perm_codes is None:
            perm_ids = list(perm_map.values())
        else:
            perm_ids = [perm_map[c] for c in perm_codes if c in perm_map]

        await db.execute(role_permissions.delete().where(role_permissions.c.role_id == role.id))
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
    print("  [+] 为 admin 用户分配管理员角色")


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
            print("\n[DONE] RBAC 初始化完成")

        except Exception as e:
            await db.rollback()
            print(f"\n[ERROR] 初始化失败: {e}", file=sys.stderr)
            raise


if __name__ == "__main__":
    asyncio.run(main())
