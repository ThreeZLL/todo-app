-- AI 周报总结表
CREATE TABLE IF NOT EXISTS `ai_weekly_summaries` (
    `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
    `user_id` BIGINT NOT NULL COMMENT '用户ID',
    `week_start` VARCHAR(10) NOT NULL COMMENT '周报起始日期 YYYY-MM-DD',
    `week_end` VARCHAR(10) NOT NULL COMMENT '周报结束日期 YYYY-MM-DD',
    `title` VARCHAR(200) NOT NULL COMMENT '周报标题',
    `summary` TEXT NOT NULL COMMENT 'AI 生成的周报总结内容',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    INDEX `idx_user_id` (`user_id`),
    INDEX `idx_user_week` (`user_id`, `week_start`, `week_end`),
    INDEX `idx_created_at` (`created_at`),
    CONSTRAINT `fk_ai_weekly_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI 周报总结';

-- 若表已存在，补充 updated_at 列与唯一索引
ALTER TABLE `ai_weekly_summaries`
    ADD COLUMN IF NOT EXISTS `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间';

-- 删除同一周的重复记录（保留最新一条），然后添加唯一索引
DELETE s1 FROM `ai_weekly_summaries` s1
INNER JOIN `ai_weekly_summaries` s2
ON s1.`user_id` = s2.`user_id`
   AND s1.`week_start` = s2.`week_start`
   AND s1.`week_end` = s2.`week_end`
   AND s1.`id` < s2.`id`;

ALTER TABLE `ai_weekly_summaries`
    ADD UNIQUE INDEX `uniq_user_week` (`user_id`, `week_start`, `week_end`);
