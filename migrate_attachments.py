"""
数据库迁移脚本：将 progress_logs 表的单附件字段迁移到独立的 progress_log_attachments 表。

执行步骤：
1. 创建 progress_log_attachments 表
2. 迁移旧的附件数据（attachment_name/attachment_path/attachment_type → 新表）
3. 删除 progress_logs 表的旧附件字段

使用方法：
    python migrate_attachments.py
"""

import os
import sys

import pymysql
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", "todo_app")
DB_USER = os.getenv("DB_USER", "root")
DB_PASS = os.getenv("DB_PASSWORD", "")


def run_migration() -> None:
    """执行数据库迁移。"""
    conn = pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        charset="utf8mb4",
        autocommit=False,
    )
    cursor = conn.cursor()

    try:
        # 1. 创建新表（如果不存在）
        print("Step 1: 创建 progress_log_attachments 表...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS progress_log_attachments (
                id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                log_id INT NOT NULL,
                file_name VARCHAR(255) NOT NULL COMMENT '原始文件名',
                file_path VARCHAR(500) NOT NULL COMMENT '存储路径',
                file_type VARCHAR(20) NOT NULL COMMENT '文件扩展名',
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '上传时间',
                CONSTRAINT fk_pla_log FOREIGN KEY (log_id)
                    REFERENCES progress_logs(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='进度日志附件表';
        """)
        print("  ✓ 表已就绪")

        # 2. 检查旧字段是否存在
        cursor.execute("SHOW COLUMNS FROM progress_logs LIKE 'attachment_name'")
        has_old_columns = cursor.fetchone() is not None

        if has_old_columns:
            # 3. 迁移旧附件数据
            print("Step 2: 迁移旧附件数据...")
            cursor.execute("""
                SELECT id, attachment_name, attachment_path, attachment_type
                FROM progress_logs
                WHERE attachment_name IS NOT NULL
                  AND attachment_path IS NOT NULL
                  AND attachment_type IS NOT NULL
            """)
            rows = cursor.fetchall()
            print(f"  发现 {len(rows)} 条旧附件记录")
            for log_id, name, path, ftype in rows:
                cursor.execute("""
                    INSERT INTO progress_log_attachments (log_id, file_name, file_path, file_type)
                    VALUES (%s, %s, %s, %s)
                """, (log_id, name, path, ftype))
            print(f"  ✓ 已迁移 {len(rows)} 条附件")

            # 4. 删除旧列
            print("Step 3: 删除旧附件字段...")
            for col in ("attachment_name", "attachment_path", "attachment_type"):
                cursor.execute(f"ALTER TABLE progress_logs DROP COLUMN {col}")
                print(f"  ✓ 已删除列 {col}")
        else:
            print("Step 2&3: 旧附件字段不存在，跳过迁移")

        conn.commit()
        print("\n✅ 迁移完成！")

    except Exception as e:
        conn.rollback()
        print(f"\n❌ 迁移失败，已回滚: {e}", file=sys.stderr)
        raise
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    run_migration()
