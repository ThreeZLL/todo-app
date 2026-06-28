"""迁移脚本：为 ai_weekly_summaries 表添加 updated_at 列，清理重复记录，添加唯一索引。"""

import pymysql


def main() -> None:
    """执行迁移。"""
    conn = pymysql.connect(
        host="localhost",
        port=3306,
        user="root",
        password="root",
        database="todo_app",
        charset="utf8mb4",
    )
    cursor = conn.cursor()

    # 1. 添加 updated_at 列
    try:
        cursor.execute(
            "ALTER TABLE ai_weekly_summaries "
            "ADD COLUMN IF NOT EXISTS updated_at DATETIME NOT NULL "
            "DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP "
            "COMMENT '更新时间'"
        )
        print("Step 1: updated_at column added")
    except Exception as e:
        print(f"Step 1 (column): {e}")

    # 2. 删除重复记录（保留 id 最大的那条）
    try:
        cursor.execute(
            "DELETE s1 FROM ai_weekly_summaries s1 "
            "INNER JOIN ai_weekly_summaries s2 "
            "ON s1.user_id = s2.user_id "
            "AND s1.week_start = s2.week_start "
            "AND s1.week_end = s2.week_end "
            "AND s1.id < s2.id"
        )
        print(f"Step 2: deleted {cursor.rowcount} duplicate rows")
    except Exception as e:
        print(f"Step 2 (dedup): {e}")

    # 3. 添加唯一索引
    try:
        cursor.execute(
            "ALTER TABLE ai_weekly_summaries "
            "ADD UNIQUE INDEX uniq_user_week (user_id, week_start, week_end)"
        )
        print("Step 3: unique index added")
    except Exception as e:
        print(f"Step 3 (index): {e}")

    conn.commit()
    cursor.close()
    conn.close()
    print("Migration complete!")


if __name__ == "__main__":
    main()
