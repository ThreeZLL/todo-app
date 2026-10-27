"""Small startup migrations for task management optimizations."""

import json

from sqlalchemy import text

from backend.core.database import engine


async def _column_exists(conn, table: str, column: str) -> bool:
    result = await conn.execute(text(f"SHOW COLUMNS FROM {table} LIKE :column"), {"column": column})
    return result.first() is not None


async def _table_exists(conn, table: str) -> bool:
    result = await conn.execute(text("SHOW TABLES LIKE :table"), {"table": table})
    return result.first() is not None


async def ensure_task_management_schema() -> None:
    """Create missing columns/tables used by the task management optimizations.

    The statements are idempotent at the application level: every ALTER/CREATE is
    guarded by information_schema-style checks supported by MySQL/MariaDB.
    """
    async with engine.begin() as conn:
        if not await _column_exists(conn, "progress_logs", "parent_id"):
            await conn.execute(text(
                "ALTER TABLE progress_logs ADD COLUMN parent_id INT NULL, "
                "ADD INDEX ix_progress_logs_parent_id (parent_id), "
                "ADD CONSTRAINT fk_progress_logs_parent FOREIGN KEY (parent_id) "
                "REFERENCES progress_logs(id) ON DELETE CASCADE"
            ))
        if not await _column_exists(conn, "progress_logs", "is_completed"):
            await conn.execute(text(
                "ALTER TABLE progress_logs ADD COLUMN is_completed TINYINT(1) NOT NULL DEFAULT 0, "
                "ADD INDEX ix_progress_logs_is_completed (is_completed)"
            ))
        if not await _column_exists(conn, "progress_logs", "completed_at"):
            await conn.execute(text("ALTER TABLE progress_logs ADD COLUMN completed_at DATETIME NULL"))
        if not await _column_exists(conn, "progress_logs", "is_reminded"):
            await conn.execute(text(
                "ALTER TABLE progress_logs ADD COLUMN is_reminded TINYINT(1) NOT NULL DEFAULT 0, "
                "ADD INDEX ix_progress_logs_is_reminded (is_reminded)"
            ))
        if await _table_exists(conn, "personal_plan_items"):
            if not await _column_exists(conn, "personal_plan_items", "start_time"):
                await conn.execute(text("ALTER TABLE personal_plan_items ADD COLUMN start_time TIME NULL COMMENT '计划开始时间'"))
            if not await _column_exists(conn, "personal_plan_items", "end_time"):
                await conn.execute(text("ALTER TABLE personal_plan_items ADD COLUMN end_time TIME NULL COMMENT '计划结束时间'"))
            if not await _column_exists(conn, "personal_plan_items", "is_completed"):
                await conn.execute(text("ALTER TABLE personal_plan_items ADD COLUMN is_completed TINYINT(1) NOT NULL DEFAULT 0"))
            content_column = await conn.execute(text("SHOW COLUMNS FROM personal_plan_items LIKE 'content'"))
            column = content_column.mappings().first()
            if column and str(column["Type"]).lower() != "text":
                await conn.execute(text("ALTER TABLE personal_plan_items MODIFY COLUMN content TEXT NOT NULL"))
        if not await _column_exists(conn, "todos", "task_no"):
            await conn.execute(text("ALTER TABLE todos ADD COLUMN task_no VARCHAR(32) NULL UNIQUE COMMENT '濠电姷鏁告慨鐑藉极閹间礁纾绘繛鎴欏焺閺佸銇勯幘璺烘瀾闁告瑥绻愯灃闁挎繂鎳庨弸銈夋煛娴ｅ壊鍎戦柟鎻掓啞閹棃濡搁妷褏鏉介梻渚€娼ц墝闁哄懏绮撳畷鎴﹀礋椤栨稓鍙勯棅顐㈡处閹歌崵鎷归敓鐘崇叆婵炴垶鐟х粻鐐存叏婵犲啯銇濈€规洦鍋婂畷鐔碱敊閻愵剦鈧洭姊绘担鍛婂暈闁告梹鍨垮畷婵囧緞閹邦剙鍤?"))
        if not await _column_exists(conn, "todos", "deleted_at"):
            await conn.execute(text("ALTER TABLE todos ADD COLUMN deleted_at DATETIME NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囬梻浣虹帛閸旀洟顢氶鐘典笉濡わ絽鍟悡鍐喐濠婂牆绀堟慨妯块哺瀹曞弶绻涢幋娆忕仼鐎瑰憡绻冮妵鍕箻閸楃偟浠奸悗娈垮枙閸楁娊骞冨Δ鈧埢鎾诲垂椤旂晫褰梻渚€娼荤紞鍥╁緤娴犲鍋╅梺鍨儑闂勫嫮绱掔€ｎ亞浠㈢€规挸妫濆铏圭磼濡崵顦ラ梺绋匡工椤嘲鐣?"))
        if not await _column_exists(conn, "todos", "deleted_by"):
            await conn.execute(text("ALTER TABLE todos ADD COLUMN deleted_by BIGINT NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囬梻浣虹帛閸旀洟顢氶鐘典笉濡わ絽鍟悡鍐喐濠婂牆绀堟慨妯块哺瀹曞弶绻涢幋娆忕仼鐎瑰憡绻冮妵鍕箻鐠哄搫澹夐梺鍛婃煥椤﹁京妲愰幘瀛樺缂佸绨遍崑鎾诲传閵壯呯厠闁荤姾妗ㄧ拃锕傚吹閺囩姵鍠愰柡鍐ㄧ墢瀹?"))
        if not await _table_exists(conn, "quick_links"):
            await conn.execute(text(
                "CREATE TABLE quick_links ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL COMMENT '闂傚倸鍊搁崐鎼佸磹閻戣姤鍤勯柛顐ｆ磵閳ь剨绠撳畷濂稿閳ュ啿绨ラ梻浣稿閸嬩線宕曟潏鈺侇棜闁秆勵殔缁狙囨煕椤愵偄浜滃ù婊勭墪闇夋繝濠傛－濞兼劗绱掔紒妯兼创妤犵偛顑呴埢搴ょ疀閺囨碍鍋呴梻浣藉吹閸犳劙鎮锋潏銊ょ箚闁搞儺鍓欓悞鍨亜閹哄棗浜剧紓浣哄Т缁夌懓鐣烽弴銏犵闁绘劏鏅滈悘?,"
                "description VARCHAR(255) NULL COMMENT '闂傚倸鍊搁崐宄懊归崶褏鏆﹂柛顭戝亝閸欏繘鏌℃径瀣婵炲樊浜滃洿婵犮垼娉涢鍛闁秵鈷戦梻鍫熶緱閻掗箖鏌?,"
                "url VARCHAR(500) NOT NULL COMMENT '缂傚倸鍊搁崐鎼佸磹閹间礁纾归柟闂寸绾惧綊鏌熼梻瀵割槮闁汇値鍠楅妵鍕冀椤愵澀绮堕梺鎼炲妼閸婂灝顫忔繝姘唶闁绘柨澧庣换渚€姊?,"
                "icon VARCHAR(10) NULL COMMENT '闂傚倸鍊搁崐鎼佸磹閻戣姤鍊块柨鏇炲€哥粻鏍煕椤愶絾绀€缁炬儳娼￠弻鐔煎箚閻楀牜妫勭紒鐐劤椤兘寮婚悢鐓庣鐟滃繒鏁☉銏＄厱閻庯綆浜跺Ο鈧梺鍝勮閸斿矂鍩為幋锕€骞㈤柍鍝勫€愰敃鈧埞鎴﹀煡閸℃ぞ绨奸梺鎸庢磸閸ㄨ棄顕ｇ拠娴嬫闁靛繒濮堥妸鈺傜厵閻庢稒顭囩粻鏍煕閿濆棙銇濋柡?,"
                "theme VARCHAR(30) NULL COMMENT '濠电姷鏁告慨鐑藉极閹间礁纾婚柣鎰惈閸ㄥ倿鏌涢锝嗙缂佺姳鍗抽弻鐔兼⒒绾惧鍞归梺閫炲苯澧剧紒鐘虫崌楠炲啫顭ㄩ崟顒€寮块梺纭呭焽閸斿本绂?,"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗ù锝夋交閼板潡姊洪鈧粔瀵稿閸ф鐓忛柛顐ｇ箖婢跺嫰鏌￠崱妯肩煉闁哄瞼鍠栭幃婊兾熷ú缁樷挅濠电姵顔栭崰娑樷枍閺囥垹桅闁告洦鍨扮粻濠氭偣閾忕懓鍔嬮柣搴ㄧ畺濮婅櫣绮欓幐搴㈠闯闂佸摜濮甸悧鐘诲箖閿熺媭鏁冮柨鏇楀亾闁绘劕锕弻鏇熺節韫囨洜鏆犵紒鐐緲缁夌數鎹?,"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠Χ閸屾矮澹曞┑顔矫畷顒勫储鐎电硶鍋撶憴鍕妞ゎ偄顦遍埀顒勬涧閵堢顕ｉ崼鏇炵闁绘ê鐏氬В搴㈢節閻㈤潧浠﹂柟绋款煼瀹曟椽宕橀鑲╋紱闂佽鍎抽悘鍫ュ磻閹捐埖鍠嗛柛鏇ㄥ墰閿涙﹢姊虹粙鎸庢崳闁轰礁顭锋俊瀛樻媴缁洘顫嶅┑顔筋殔濡盯宕ｉ崱娑欌拺闁告稑锕ユ径鍕煕閹炬潙鍝烘い?,"
                "created_by BIGINT NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海鐣鹃悷婊勭矒瀹曠敻鎮㈤幖鐐扮盎闂佸啿鎼€氼剟鎯冮搹鍦＜閺夊牄鍔屽ù顕€鏌涢埡浣割伃鐎规洘锕㈤垾锕傚箣閻愭惌妯?,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海顔夐梺閫涘嵆濞佳冣枔椤撶姷纾藉〒姘搐娴滄粎绱掓径濠勭Ш鐎殿喛顕ч埥澶愬閳哄倹娅囬梻浣瑰缁诲倸螞濞戔懞鍥Ω閳哄倵鎷?,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠煕濮橆厽銇濆┑陇鍩栧鍕偓锝庝簷濡叉劙姊绘笟鈧褑澧濋梺鍝勬噺閻╊垶骞忛幋锔藉亜閻忓繋鐒﹂弬鈧梻浣虹帛閿氱€殿喖鐖奸獮鏍箛椤斿墽锛滃銈嗗姂閸ㄧ粯鏅ラ梻浣告惈閺堫剟鎯勯鐐偓渚€寮撮姀鈩冩珳闂佺硶鍓濋悷顖毼ｆ导瀛樷拻?,"
                "INDEX ix_quick_links_created_by (created_by)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        # Existing deployments already have this nullable column.  Re-applying
        # the legacy comment migration can fail when old comments are malformed.
        default_quick_links = (
            ("Baidu", "Search and web resources", "https://www.baidu.com/", "B", "baidu", 1),
            ("DeepSeek", "DeepSeek AI assistant", "https://chat.deepseek.com/", "D", "deepseek", 2),
            ("ChatGPT", "OpenAI ChatGPT assistant", "https://chatgpt.com/", "C", "chatgpt", 3),
            ("Tongyi", "Tongyi AI assistant", "https://www.tongyi.com/", "T", "tongyi", 4),
        )
        for name, description, url, icon, theme, sort_order in default_quick_links:
            await conn.execute(text(
                "INSERT INTO quick_links (name, description, url, icon, theme, sort_order, is_active, created_by) "
                "SELECT :name, :description, :url, :icon, :theme, :sort_order, 1, NULL FROM DUAL "
                "WHERE NOT EXISTS (SELECT 1 FROM quick_links WHERE name = :name AND url = :url)"
            ), {
                "name": name,
                "description": description,
                "url": url,
                "icon": icon,
                "theme": theme,
                "sort_order": sort_order,
            })
        if not await _table_exists(conn, "todo_operation_logs"):
            await conn.execute(text(
                "CREATE TABLE todo_operation_logs ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "todo_id BIGINT NOT NULL,"
                "operator_id BIGINT NULL,"
                "action VARCHAR(50) NOT NULL,"
                "action_label VARCHAR(100) NOT NULL,"
                "before_text TEXT NULL,"
                "after_text TEXT NULL,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "INDEX ix_todo_operation_logs_todo_id (todo_id),"
                "INDEX ix_todo_operation_logs_operator_id (operator_id)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _table_exists(conn, "progress_log_attachments"):
            await conn.execute(text(
                "CREATE TABLE progress_log_attachments ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "log_id BIGINT NOT NULL COMMENT 'Progress log ID',"
                "file_name VARCHAR(255) NOT NULL COMMENT 'Original file name',"
                "file_path VARCHAR(500) NOT NULL COMMENT 'Stored file path',"
                "file_type VARCHAR(20) NOT NULL COMMENT 'File extension',"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'Soft delete flag',"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT 'Sort order',"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Upload time',"
                "INDEX ix_progress_log_attachments_log_id (log_id),"
                "INDEX ix_progress_log_attachments_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "progress_log_attachments"):
            if not await _column_exists(conn, "progress_log_attachments", "is_deleted"):
                await conn.execute(text(
                    "ALTER TABLE progress_log_attachments "
                    "ADD COLUMN is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'Soft delete flag'"
                ))
                await conn.execute(text(
                    "CREATE INDEX ix_progress_log_attachments_is_deleted "
                    "ON progress_log_attachments (is_deleted)"
                ))
            if not await _column_exists(conn, "progress_log_attachments", "sort_order"):
                await conn.execute(text(
                    "ALTER TABLE progress_log_attachments "
                    "ADD COLUMN sort_order INT NOT NULL DEFAULT 0 COMMENT 'Sort order'"
                ))
        if not await _table_exists(conn, "work_types"):
            await conn.execute(text(
                "CREATE TABLE work_types ("
                "id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL UNIQUE COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭箞瀹曟垹鈧綆鍠楅悡鏇熴亜閹扳晛鈧洟寮稿鍡樺弿婵鐗忛悾閬嶆煃鐟欏嫬鐏撮柟顔界懇瀵爼骞嬮悩杈敇闂傚倷鐒︾€笛呭枈瀹ュ桅闁告洦鍨板Λ姗€鏌涢弻顓滃€曢幆鍫ユ⒒娴ｅ憡鎯堥柡鍫墰缁瑩骞嬮敂鑲╃◤濠电娀娼ч鎰板极閸℃稒鐓曢悘鐐舵閳ь剙鐖煎畷鎰旈崨顓犵暫?,"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗ù锝夋交閼板潡姊洪鈧粔瀵稿閸ф鐓忛柛顐ｇ箖婢跺嫰鏌￠崱妯肩煉闁哄瞼鍠栭幃婊兾熷ú缁樷挅濠电姵顔栭崰娑樷枍閺囥垹桅闁告洦鍨扮粻濠氭偣閾忕懓鍔嬮柣搴ㄧ畺濮婅櫣绮欓幐搴㈠闯闂佸摜濮甸悧鐘诲箖閿熺媭鏁冮柨鏇楀亾闁绘劕锕弻鏇熺節韫囨洜鏆犵紒鐐緲缁夌數鎹?,"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠Χ閸屾矮澹曞┑顔矫畷顒勫储鐎电硶鍋撶憴鍕妞ゎ偄顦遍埀顒勬涧閵堢顕ｉ崼鏇炵闁绘ê鐏氬В搴㈢節閻㈤潧浠﹂柟绋款煼瀹曟椽宕橀鑲╋紱闂佽鍎抽悘鍫ュ磻閹捐埖鍠嗛柛鏇ㄥ墰閿涙﹢姊虹粙鎸庢崳闁轰礁顭锋俊瀛樻媴缁洘顫嶅┑顔筋殔濡盯宕ｉ崱娑欌拺闁告稑锕ユ径鍕煕閹炬潙鍝烘い?,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海顔夐梺閫涘嵆濞佳冣枔椤撶姷纾藉〒姘搐娴滄粎绱掓径濠勭Ш鐎殿喛顕ч埥澶愬閳哄倹娅囬梻浣瑰缁诲倸螞濞戔懞鍥Ω閳哄倵鎷?,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠煕濮橆厽銇濆┑陇鍩栧鍕偓锝庝簷濡叉劙姊绘笟鈧褑澧濋梺鍝勬噺閻╊垶骞忛幋锔藉亜閻忓繋鐒﹂弬鈧梻浣虹帛閿氱€殿喖鐖奸獮鏍箛椤斿墽锛滃銈嗗姂閸ㄧ粯鏅ラ梻浣告惈閺堫剟鎯勯鐐偓渚€寮撮姀鈩冩珳闂佺硶鍓濋悷顖毼ｆ导瀛樷拻?"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _column_exists(conn, "todos", "work_type_id"):
            await conn.execute(text("ALTER TABLE todos ADD COLUMN work_type_id INT NULL COMMENT '闂傚倸鍊峰ù鍥敋瑜嶉～婵嬫晝閸岋妇绋忔繝銏ｅ煐閸旀洜绮婚弽顓熺厱妞ゆ劧绲剧粈鈧紒鐐劤濞硷繝寮婚悢灏佹灁闁割煈鍠楅悘鎾剁磽娴ｆ彃浜炬繝鐢靛Т濞诧箓鎮″☉銏＄厱闁规壋鏅涙俊濂告煃瑜滈崜婵嗙暦閸偆顩查柟闂寸劍閸嬨劑鏌涘☉姗堝伐濞寸媭鍨跺娲箹閻愭彃濮舵繛瀛樼矋缁捇骞嗛崘顭嬫椽顢旈崨顖氬笚闁荤喐绮嶇划鎾崇暦濠婂啠妲堟俊顖氬槻瀵版摖闂傚倸鍊搁崐鎼佸磹閻戣姤鍊块柨鏃堟暜閸嬫挾绮☉妯诲櫧闁活厽鐟╅弻鐔衡偓娑欘焽缁犮儵鏌ｉ幒宥囩煓闁哄矉缍侀、鏃堝川椤栨粍鍣發=闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈡晜閽樺缃曟繝鐢靛Т閿曘倗鈧凹鍣ｉ妴鍛村矗婢跺瞼鐦堟繝鐢靛Т閸婄粯鏅堕弴銏＄厱闁靛鍎遍埀顒€娼￠悰顕€寮介妸锔剧Ф闂佸憡鎸嗛崟顐¤繕闂備浇顕х换鎰崲濡警鐒界憸鏂匡耿娓氣偓濮婅櫣绮欑捄銊ь啈闂佺顑嗛崝娆撶嵁婵犲洤宸濇い鏍ㄧ矌閿涙粓姊?"))
            await conn.execute(text("CREATE INDEX ix_todos_work_type_id ON todos (work_type_id)"))
        work_type_count = await conn.execute(text("SELECT COUNT(*) FROM work_types"))
        if int(work_type_count.scalar_one() or 0) == 0:
            for name, sort_order in (("Default", 1), ("Development", 2), ("Operations", 3)):
                await conn.execute(text(
                    "INSERT INTO work_types (name, sort_order, is_active) "
                    "VALUES (:name, :sort_order, 1)"
                ), {"name": name, "sort_order": sort_order})
        if not await _table_exists(conn, "construction_units"):
            await conn.execute(text(
                "CREATE TABLE construction_units ("
                "id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL UNIQUE COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭箞瀹曟垹鈧綆鍠楅悡鏇熴亜閹扳晛鈧洟寮稿鍡樺弿婵鐗忛悾閬嶆煃鐟欏嫬鐏撮柟顔界懇瀵爼骞嬮悩杈敇闂傚倷鐒︾€笛呭枈瀹ュ桅闁告洦鍨板Λ姗€鏌涢弻顓滃€曢幆鍫ユ⒒娴ｅ憡鎯堥柡鍫墰缁瑩骞嬮敂鑲╃◤濠电娀娼ч鎰板极閸℃稒鐓曢悘鐐舵閳ь剙鐖煎畷鎰旈崨顓犵暫?,"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗ù锝夋交閼板潡姊洪鈧粔瀵稿閸ф鐓忛柛顐ｇ箖婢跺嫰鏌￠崱妯肩煉闁哄瞼鍠栭幃婊兾熷ú缁樷挅濠电姵顔栭崰娑樷枍閺囥垹桅闁告洦鍨扮粻濠氭偣閾忕懓鍔嬮柣搴ㄧ畺濮婅櫣绮欓幐搴㈠闯闂佸摜濮甸悧鐘诲箖閿熺媭鏁冮柨鏇楀亾闁绘劕锕弻鏇熺節韫囨洜鏆犵紒鐐緲缁夌數鎹?,"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠Χ閸屾矮澹曞┑顔矫畷顒勫储鐎电硶鍋撶憴鍕妞ゎ偄顦遍埀顒勬涧閵堢顕ｉ崼鏇炵闁绘ê鐏氬В搴㈢節閻㈤潧浠﹂柟绋款煼瀹曟椽宕橀鑲╋紱闂佽鍎抽悘鍫ュ磻閹捐埖鍠嗛柛鏇ㄥ墰閿涙﹢姊虹粙鎸庢崳闁轰礁顭锋俊瀛樻媴缁洘顫嶅┑顔筋殔濡盯宕ｉ崱娑欌拺闁告稑锕ユ径鍕煕閹炬潙鍝烘い?,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海顔夐梺閫涘嵆濞佳冣枔椤撶姷纾藉〒姘搐娴滄粎绱掓径濠勭Ш鐎殿喛顕ч埥澶愬閳哄倹娅囬梻浣瑰缁诲倸螞濞戔懞鍥Ω閳哄倵鎷?,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠煕濮橆厽銇濆┑陇鍩栧鍕偓锝庝簷濡叉劙姊绘笟鈧褑澧濋梺鍝勬噺閻╊垶骞忛幋锔藉亜閻忓繋鐒﹂弬鈧梻浣虹帛閿氱€殿喖鐖奸獮鏍箛椤斿墽锛滃銈嗗姂閸ㄧ粯鏅ラ梻浣告惈閺堫剟鎯勯鐐偓渚€寮撮姀鈩冩珳闂佺硶鍓濋悷顖毼ｆ导瀛樷拻?"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        construction_unit_count = await conn.execute(text("SELECT COUNT(*) FROM construction_units"))
        if int(construction_unit_count.scalar_one() or 0) == 0:
            for name, sort_order in (("Default", 1), ("Development", 2), ("Operations", 3)):
                await conn.execute(text(
                    "INSERT INTO construction_units (name, sort_order, is_active) "
                    "VALUES (:name, :sort_order, 1)"
                ), {"name": name, "sort_order": sort_order})
        if not await _table_exists(conn, "project_progress_types"):
            await conn.execute(text(
                "CREATE TABLE project_progress_types ("
                "id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL UNIQUE COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭箞瀹曟垹鈧綆鍠楅悡鏇熴亜閹扳晛鈧洟寮稿鍡樺弿婵鐗忛悾閬嶆煃鐟欏嫬鐏撮柟顔界懇瀵爼骞嬮悩杈敇闂傚倷鐒︾€笛呭枈瀹ュ桅闁告洦鍨板Λ姗€鏌涢弻顓滃€曢幆鍫ユ⒒娴ｅ憡鎯堥柡鍫墰缁瑩骞嬮敂鑲╃◤濠电娀娼ч鎰板极閸℃稒鐓曢悘鐐舵閳ь剙鐖煎畷鎰旈崨顓犵暫?,"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗ù锝夋交閼板潡姊洪鈧粔瀵稿閸ф鐓忛柛顐ｇ箖婢跺嫰鏌￠崱妯肩煉闁哄瞼鍠栭幃婊兾熷ú缁樷挅濠电姵顔栭崰娑樷枍閺囥垹桅闁告洦鍨扮粻濠氭偣閾忕懓鍔嬮柣搴ㄧ畺濮婅櫣绮欓幐搴㈠闯闂佸摜濮甸悧鐘诲箖閿熺媭鏁冮柨鏇楀亾闁绘劕锕弻鏇熺節韫囨洜鏆犵紒鐐緲缁夌數鎹?,"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠Χ閸屾矮澹曞┑顔矫畷顒勫储鐎电硶鍋撶憴鍕妞ゎ偄顦遍埀顒勬涧閵堢顕ｉ崼鏇炵闁绘ê鐏氬В搴㈢節閻㈤潧浠﹂柟绋款煼瀹曟椽宕橀鑲╋紱闂佽鍎抽悘鍫ュ磻閹捐埖鍠嗛柛鏇ㄥ墰閿涙﹢姊虹粙鎸庢崳闁轰礁顭锋俊瀛樻媴缁洘顫嶅┑顔筋殔濡盯宕ｉ崱娑欌拺闁告稑锕ユ径鍕煕閹炬潙鍝烘い?,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海顔夐梺閫涘嵆濞佳冣枔椤撶姷纾藉〒姘搐娴滄粎绱掓径濠勭Ш鐎殿喛顕ч埥澶愬閳哄倹娅囬梻浣瑰缁诲倸螞濞戔懞鍥Ω閳哄倵鎷?,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠煕濮橆厽銇濆┑陇鍩栧鍕偓锝庝簷濡叉劙姊绘笟鈧褑澧濋梺鍝勬噺閻╊垶骞忛幋锔藉亜閻忓繋鐒﹂弬鈧梻浣虹帛閿氱€殿喖鐖奸獮鏍箛椤斿墽锛滃銈嗗姂閸ㄧ粯鏅ラ梻浣告惈閺堫剟鎯勯鐐偓渚€寮撮姀鈩冩珳闂佺硶鍓濋悷顖毼ｆ导瀛樷拻?"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        progress_type_count = await conn.execute(text("SELECT COUNT(*) FROM project_progress_types"))
        if int(progress_type_count.scalar_one() or 0) == 0:
            for name, sort_order in (("Default", 1), ("Development", 2), ("Operations", 3)):
                await conn.execute(text(
                    "INSERT INTO project_progress_types (name, sort_order, is_active) "
                    "VALUES (:name, :sort_order, 1)"
                ), {"name": name, "sort_order": sort_order})
        if not await _table_exists(conn, "project_types"):
            await conn.execute(text(
                "CREATE TABLE project_types ("
                "id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name VARCHAR(100) NOT NULL UNIQUE COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭矌缁濡烽敂杞扮盎闂佸搫鍟犻崑鎾绘煕鎼淬垹鈻曠€殿喖鍟胯灃闁告侗鍠氶崢浠嬫⒑缂佹◤顏勵嚕閸撲胶鐭氶柛褎顨嗛崐鍫曠叓閸ャ劍鈷掗柟鍐叉喘閺屾盯鍩為幆褌澹曞┑锛勫亼閸婃牜鏁幒妤€纾归柟闂寸閸屻劑鎮楅悽鐢点€婇柛瀣尵閹叉挳宕熼鍌︾喘闂備胶顭堥柊锝嗙閸洏鈧礁螣閼姐倝妾紓浣割儓濞夋洟宕?,"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗ù锝夋交閼板潡姊洪鈧粔瀵稿閸ф鐓忛柛顐ｇ箖婢跺嫰鏌￠崱妯肩煉闁哄瞼鍠栭幃婊兾熷ú缁樷挅濠电姵顔栭崰娑樷枍閺囥垹桅闁告洦鍨扮粻濠氭偣閾忕懓鍔嬮柣搴ㄧ畺濮婅櫣绮欓幐搴㈠闯闂佸摜濮甸悧鐘诲箖閿熺媭鏁冮柨鏇楀亾闁绘劕锕弻鏇熺節韫囨洜鏆犵紒鐐緲缁夌數鎹?,"
                "is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠Χ閸屾矮澹曞┑顔矫畷顒勫储鐎电硶鍋撶憴鍕妞ゎ偄顦遍埀顒勬涧閵堢顕ｉ崼鏇炵闁绘ê鐏氬В搴㈢節閻㈤潧浠﹂柟绋款煼瀹曟椽宕橀鑲╋紱闂佽鍎抽悘鍫ュ磻閹捐埖鍠嗛柛鏇ㄥ墰閿涙﹢姊虹粙鎸庢崳闁轰礁顭锋俊瀛樻媴缁洘顫嶅┑顔筋殔濡盯宕ｉ崱娑欌拺闁告稑锕ユ径鍕煕閹炬潙鍝烘い?,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海顔夐梺閫涘嵆濞佳冣枔椤撶姷纾藉〒姘搐娴滄粎绱掓径濠勭Ш鐎殿喛顕ч埥澶愬閳哄倹娅囬梻浣瑰缁诲倸螞濞戔懞鍥Ω閳哄倵鎷?,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠煕濮橆厽銇濆┑陇鍩栧鍕偓锝庝簷濡叉劙姊绘笟鈧褑澧濋梺鍝勬噺閻╊垶骞忛幋锔藉亜閻忓繋鐒﹂弬鈧梻浣虹帛閿氱€殿喖鐖奸獮鏍箛椤斿墽锛滃銈嗗姂閸ㄧ粯鏅ラ梻浣告惈閺堫剟鎯勯鐐偓渚€寮撮姀鈩冩珳闂佺硶鍓濋悷顖毼ｆ导瀛樷拻?"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        project_type_count = await conn.execute(text("SELECT COUNT(*) FROM project_types"))
        if int(project_type_count.scalar_one() or 0) == 0:
            for name, sort_order in (("Default", 1), ("Development", 2), ("Operations", 3)):
                await conn.execute(text(
                    "INSERT INTO project_types (name, sort_order, is_active) "
                    "VALUES (:name, :sort_order, 1)"
                ), {"name": name, "sort_order": sort_order})
        if not await _table_exists(conn, "digital_projects"):
            await conn.execute(text(
                "CREATE TABLE digital_projects ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "construction_unit_id INT NOT NULL COMMENT '闂傚倸鍊峰ù鍥敋瑜嶉湁闁绘垼妫勭壕濠氭煥濠靛棭妲哥痪鎹愵潐缁绘繈妫冨☉姘叡缂佺偓宕樻慨銈夊箞閵娿儺娼ㄩ柍褜鍓熻矾闁稿瞼鍋涢弸浣糕攽閻樺弶澶勯柣鎾寸洴閺屾盯濡烽敐鍛闂佽绻嗛弲婵嬫儉椤忓牜鏁囨繛鎴灻兼竟鏇㈡⒒閸屾艾鈧绮堟笟鈧獮鏍敃閳锋碍妞介弫鍐焵椤掑嫸缍栨繝闈涱儏鎯熼悷婊冪箻閹矂骞橀崜浣癸紡闂佺粯顨呴悧濠囧箟?,"
                "project_name VARCHAR(200) NOT NULL COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖炴⒑缂佹ê鐏﹂柨姘亜閺囶澀鎲鹃柡灞稿墲瀵板嫮鈧綆浜炴导鍥偠濮橆厾绠為柡宀嬬稻閹棃鏁嶉崟顓熸闂備胶顭堟绋跨暦椤掑嫬鐓?,"
                "project_type_id INT NULL COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭矌缁濡烽敂杞扮盎闂佸搫鍟犻崑鎾绘煕鎼淬垹鈻曠€殿喖鍟胯灃闁告侗鍠氶崢浠嬫⒑缂佹◤顏勵嚕閸撲胶鐭氶柛褎顨嗛崐鍫曠叓閸ャ劍鈷掗柟鍐叉喘閺屾盯鍩為幆褌澹曞┑锛勫亼閸婃牜鏁幒鎾愁嚤闁糕剝绋掗崑?,"
                "system_intro TEXT NULL COMMENT '缂傚倸鍊搁崐鎼佸磹閹间礁纾瑰瀣椤愪粙鏌ㄩ悢鍝勑㈤柛銊ュ€垮濠氬醇閻旀亽鈧帡鏌￠崱顓犵暤闁哄矉缍佹慨鈧柕鍫濇闁款參姊洪幖鐐插缂佽鐗撳濠氭晲婢跺﹦顓洪梺缁樺灥濡盯宕濆畡閭︽富闁靛牆鍊瑰▍鍥煕韫囨棑鑰挎鐐插暙铻栭柛娑卞枟濞呮粓鏌熼懖鈺勊夐柍褜鍓氶崜姘焽妤ｅ啯鈷?,"
                "vendor VARCHAR(200) NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫鎾绘偐閾忣偅鐝ㄩ梻鍌氬€烽懗鍫曗€﹂崼銉︽櫇闁靛鏅涚粻鏍煕瀹€鈧崑鎴﹀焵?,"
                "project_progress_id INT NULL COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭箞瀹曟垹鈧綆鍠楅悡鏇熴亜閹扳晛鈧洟寮稿鍡樺弿婵鐗忛悾閬嶆煃鐟欏嫬鐏撮柟顔界懇瀵爼骞嬮悩杈敇闂傚倷鐒︾€笛呭枈瀹ュ桅闁告洦鍨板Λ妯荤箾閸℃瑥浜炬い鎾剁',"
                "project_progress VARCHAR(100) NULL COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭箞瀹曟垹鈧綆鍠楅悡鏇熴亜閹扳晛鈧洟寮稿鍡樺弿婵鐗忛悾閬嶆煃鐟欏嫬鐏撮柟顔界懇瀵爼骞嬮悩杈敇闂傚倷鐒︾€笛呭枈瀹ュ桅闁告洦鍨板Λ姗€鏌涢弻顓滃€曢幆鍫ユ⒒娴ｅ憡鎯堥悶姘煎亰瀹曟繂鐣濋崟顐ゅ弨婵犮垼娉涜癌闁绘柨鍚嬮崑鍌炲箹閹碱厼鏋熸慨锝呮喘濮婂宕掑▎鎴М闂佺顕滅换婵嬪箠濠靛洢鍋呴柛鎰亾閺呯偤姊洪幖鐐插姶闁告挻鐟╅幃鐐哄垂椤愮姳绨婚梺鐟版惈濡绂嶉幆褉鏀介柣姗嗗亜娴滈箖姊绘笟鍥у缂佸顕划濠氭偐缂佹鍘甸梺缁樺姦閸撴瑦鏅堕鐐寸厱闁绘棃鏀遍崳褰掓煃鐟欏嫬鐏撮柟顔规櫇閳ь剙婀辨慨鎾夊┑瀣拺婵炶尪顕ч獮妤併亜閵娿儻韬€殿喛顕ч埥澶娢熼柨瀣偓濠氭椤愩垺绁紒鑼亾閺呫儵姊婚崒娆愮グ妞ゆ泦鍛亾閸偄娴€规洘濞婇弫鎰緞婵犲懏鎲伴梻浣芥硶閸犳挻鎱ㄩ幘顔界厑闁搞儯鍔婃禍婊堟煙閹佃櫕娅呴柣蹇婃櫊閺屽秹鏌ㄧ€ｎ偆顦紓?,"
                "start_date DATE NULL COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭矌閻ヮ亣顦崇紒缁樼洴瀹曞崬螣閸濆嫬袘婵犵數鍋涢悧鍕礉閹存繍娼栨繛宸簼閻掑鏌ｉ幇顖氳敿閻庢碍婢橀…鑳檨闁搞劌鐖煎濠氭偄閸濄儳鎳濋梺鍓茬厛閸犳牠鈥栫€ｎ喗鈷戦梺顐ゅ仜閼活垱鏅堕崜褏纾界€广儱鎳忛ˉ銏⑩偓瑙勬礃閸ㄥ灝鐣烽妸銉桨闁靛牆鎳忕粚鎸庛亜閿曚緡娼愰柟?,"
                "end_date DATE NULL COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭矌缁濡烽敂杞扮盎闂佸搫鍊搁悘婵嬪煕閺冨牊鐓ユ繛鎴炵懅閻帗鎱ㄦ繝鍛仩闁瑰弶鎸冲畷鐔碱敃閵忕姌鎴︽⒒娴ｅ壊鍚旈柡澶婄仢椤绻涚€涙鐭嬮柟顔煎€搁悾鐑藉础閻愨晜顫嶅┑鐐叉閸ㄧ敻鐛幇鐗堚拻濞达絽鎲￠崯鐐烘煕閺冣偓閸ㄥ灝鐣峰┑鍥ㄥ劅闁靛鍎插Σ顒勬⒑閹稿海绠撴俊顐ｆ⒒閹?,"
                "budget_amount DECIMAL(12,2) NULL COMMENT '濠电姷鏁告慨鐑姐€傞挊澹╋綁宕ㄩ弶鎴狅紱闂佸憡渚楅崣搴ㄦ偄閸℃ü绻嗘い鏍ㄦ皑濮ｇ偤鏌涚€ｎ偅灏い顐ｇ箞閹剝鎯旈姀銏犵秵闂傚倷娴囬鏍窗濮樿泛纾婚柟鎹愬煐瀹曞弶绻濋棃娑欙紞婵炲皷鏅滈妵鍕箻鐠虹儤鐎鹃梺缁樼箥閸嬪﹤顫忕紒妯诲缂佸顑欏Λ宀勬⒑缁嬫鍎忛柟铏姍瀹曟岸骞掗幘鏉戝妳濡炪値鍘介崹鍫曞疾濠婂嫮绡€闁汇垽娼ф牎缂佺偓婢樼粔褰掑箖閿熺姴鍗抽柕蹇嬪灩瑜板嫰姊洪幖鐐插姌闁告柨绉舵禍鎼侇敇閵忥紕鍘搁柣搴秬濞夋盯銆呴鍌滅＜?,"
                "contract_amount DECIMAL(12,2) NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫鎾绘偐閸愬弶鐤勫┑掳鍊х徊浠嬪疮椤栫偛纾婚悗锝庡枟閻撴洟鏌嶉埡浣告殶闁宠棄顦辩槐鎺楁偐瀹曞洤鈷岄梺鍝勭灱閸犳牕鐣峰鍡╂Ь闁汇埄鍨遍惄顖炲蓟閿熺姴妞藉ù锝囶焾閳峰姊洪崫鍕拱闁烩晩鍨堕妴渚€寮撮姀鈩冩珳闂佹悶鍎弲婵嬪储閹烘挷绻嗛柣鎰典簻閳ь剚娲滈幑銏ゅ箛閹垫枼鍋撻敃鍌涘€婚柦妯侯槼閹芥洖鈹戦悙鏉戠仸缂侇喖閰ｉ幃鍧楀焵椤掑嫭鈷戦悷娆忓缁€鍐╃箾閸涱喗绀嬮柟顔斤耿瀵挳鎮╅悽纰夌闯?,"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗ù锝夋交閼板潡姊洪鈧粔瀵稿閸ф鐓忛柛顐ｇ箖婢跺嫰鏌￠崱妯肩煉闁哄瞼鍠栭幃婊兾熷ú缁樷挅濠电姵顔栭崰娑樷枍閺囥垹桅闁告洦鍨扮粻濠氭偣閾忕懓鍔嬮柣搴ㄧ畺濮婅櫣绮欓幐搴㈠闯闂佸摜濮甸悧鐘诲箖閿熺媭鏁冮柨鏇楀亾闁绘劕锕弻鏇熺節韫囨洜鏆犵紒鐐緲缁夌數鎹?,"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠Χ閸屾矮澹曞┑顔矫畷顒勫储鐎电硶鍋撶憴鍕妞ゎ偄顦遍埀顒勬涧閵堢顕ｉ崼鏇炵闁绘ê鐏氬В搴㈢節閻㈤潧浠﹂柟绋款煼瀹曟椽宕橀鑲╋紱闂佽鍎抽悘鍫ュ磻閹捐埖鍠嗛柛鏇ㄥ墰椤︺劑鎮楅崗澶婁壕闂佸綊妫跨粈浣虹不閺嶎厽鐓冮柛婵嗗閺嗙喓鐥幆褍鎮戝ǎ鍥э躬椤㈡稑顭ㄩ崘銊ょ帛缂?,"
                "created_by BIGINT NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海鐣鹃悷婊勭矒瀹曠敻鎮㈤幖鐐扮盎闂佸啿鎼€氼剟鎯冮搹鍦＜閺夊牄鍔屽ù顕€鏌涢埡浣割伃鐎规洘锕㈤垾锕傚箣閻愭惌妯?,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海顔夐梺閫涘嵆濞佳冣枔椤撶姷纾藉〒姘搐娴滄粎绱掓径濠勭Ш鐎殿喛顕ч埥澶愬閳哄倹娅囬梻浣瑰缁诲倸螞濞戔懞鍥Ω閳哄倵鎷?,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠煕濮橆厽銇濆┑陇鍩栧鍕偓锝庝簷濡叉劙姊绘笟鈧褑澧濋梺鍝勬噺閻╊垶骞忛幋锔藉亜閻忓繋鐒﹂弬鈧梻浣虹帛閿氱€殿喖鐖奸獮鏍箛椤斿墽锛滃銈嗗姂閸ㄧ粯鏅ラ梻浣告惈閺堫剟鎯勯鐐偓渚€寮撮姀鈩冩珳闂佺硶鍓濋悷顖毼ｆ导瀛樷拻?,"
                "INDEX ix_digital_projects_unit_id (construction_unit_id),"
                "INDEX ix_digital_projects_type_id (project_type_id),"
                "INDEX ix_digital_projects_progress_id (project_progress_id),"
                "INDEX ix_digital_projects_sort_order (sort_order),"
                "INDEX ix_digital_projects_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "digital_projects") and not await _column_exists(conn, "digital_projects", "project_type_id"):
            await conn.execute(text("ALTER TABLE digital_projects ADD COLUMN project_type_id INT NULL COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭矌缁濡烽敂杞扮盎闂佸搫鍟犻崑鎾绘煕鎼淬垹鈻曠€殿喖鍟胯灃闁告侗鍠氶崢浠嬫⒑缂佹◤顏勵嚕閸撲胶鐭氶柛褎顨嗛崐鍫曠叓閸ャ劍鈷掗柟鍐叉喘閺屾盯鍩為幆褌澹曞┑锛勫亼閸婃牜鏁幒鎾愁嚤闁糕剝绋掗崑?"))
            await conn.execute(text("CREATE INDEX ix_digital_projects_type_id ON digital_projects (project_type_id)"))
        if await _table_exists(conn, "digital_projects") and not await _column_exists(conn, "digital_projects", "project_progress_id"):
            await conn.execute(text("ALTER TABLE digital_projects ADD COLUMN project_progress_id INT NULL COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭箞瀹曟垹鈧綆鍠楅悡鏇熴亜閹扳晛鈧洟寮稿鍡樺弿婵鐗忛悾閬嶆煃鐟欏嫬鐏撮柟顔界懇瀵爼骞嬮悩杈敇闂傚倷鐒︾€笛呭枈瀹ュ桅闁告洦鍨板Λ妯荤箾閸℃瑥浜炬い鎾剁'"))
            await conn.execute(text("CREATE INDEX ix_digital_projects_progress_id ON digital_projects (project_progress_id)"))
        if await _table_exists(conn, "digital_projects"):
            await conn.execute(text(
                "UPDATE digital_projects dp "
                "JOIN project_progress_types ppt ON ppt.name = dp.project_progress "
                "SET dp.project_progress_id = ppt.id "
                "WHERE dp.project_progress_id IS NULL AND dp.project_progress IS NOT NULL"
            ))
        if not await _table_exists(conn, "digital_project_attachments"):
            await conn.execute(text(
                "CREATE TABLE digital_project_attachments ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "project_id BIGINT NOT NULL COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭箞瀹曟洖鐣濋崟顒傚幍?,"
                "file_name VARCHAR(255) NOT NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫鎾绘偐椤愮喎浜鹃柨鏇炲€搁悙濠冦亜閹哄棗浜剧紓浣瑰姈椤ㄥ﹪鐛弽顓炵妞ゆ挾濮寸敮銊х磽閸屾氨校闁绘濞€瀵鎮㈤崗鐓庝罕闂佸壊鍋嗛崰鎾诲礄閳ユ枼鏀介柍钘夋娴滄繈鏌ㄩ弴妯虹伈鐎殿喛顕ч埥澶愬閻樻牓鍔嶉妵鍕冀椤愵澀娌銈呴缁夋挳鈥旈崘顔嘉ч柛鈩冾殔椤牏绱撴笟鍥ф灍闁荤啿鏅涢?,"
                "file_path VARCHAR(500) NOT NULL COMMENT '闂傚倸鍊搁崐宄懊归崶顒夋晪鐟滃繘鍩€椤掍胶鈻撻柡鍛箘閸掓帒鈻庨幘宕囶唺濠德板€撻悞锕€鈻嶉弮鍫熲拻闁稿本鐟ㄩ崗灞俱亜椤撶偟澧︽い銏＄墵瀹曘劑顢涘鍛帬闂備礁澹婇崑鍛洪弽顐や笉闁哄被鍎查悡鏇㈡煛閸ャ儱濡奸柣蹇涗憾閺屸剝鎷呴崫銉愶綁鏌熸笟鍨閾伙絽顭块崜渚囩劸闁诡垰鐗撳?,"
                "file_type VARCHAR(20) NOT NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈡晝閳ь剛澹曢崷顓犵＜閻庯綆鍋撶槐鈺傜箾瀹割喕绨奸柡鍛叀閺屾稑鈽夐崣妯煎嚬闂佽楠搁…宄邦潖濞差亝顥堟繛鎴炴皑閻ゅ嫰姊虹粙鍖℃敾婵炲弶绮庨崚鎺撶節濮橆儵銊╂煃閸濆嫬鈧宕㈤幘缁樼厸濠㈣泛鑻禒锕€鈹戦娆戠煓鐎规洘顨堟禒锕傚礈瑜忛鏇㈡⒑缁嬭法绠伴柛姘儔钘熼柛顐犲劜閻?,"
                "file_size BIGINT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈡晝閳ь剛澹曢崷顓犵＜閻庯綆鍋撶槐鈺傜箾瀹割喕绨奸柡鍛叀閺屾稑鈽夐崣妯煎嚬闂佽楠搁…宄邦潖濞差亝顥堟繛鎴炴皑閻ｉ箖姊洪柅鐐茶嫰婢ь喚鐥紒銏犲箻缂侇噯缍侀幃娆撴倻濡桨鐢绘繝鐢靛Т閿曘倝宕悧鍫熸珡闂?,"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗ù锝夋交閼板潡姊洪鈧粔瀵稿閸ф鐓忛柛顐ｇ箖婢跺嫰鏌￠崱妯肩煉闁哄瞼鍠栭幃婊兾熷ú缁樷挅濠电姵顔栭崰娑樷枍閺囥垹桅闁告洦鍨扮粻濠氭偣閾忕懓鍔嬮柣搴ㄧ畺濮婅櫣绮欓幐搴㈠闯闂佸摜濮甸悧鐘诲箖閿熺媭鏁冮柨鏇楀亾闁绘劕锕弻鏇熺節韫囨洜鏆犵紒鐐緲缁夌數鎹?,"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠Χ閸屾矮澹曞┑顔矫畷顒勫储鐎电硶鍋撶憴鍕妞ゎ偄顦遍埀顒勬涧閵堢顕ｉ崼鏇炵闁绘ê鐏氬В搴㈢節閻㈤潧浠﹂柟绋款煼瀹曟椽宕橀鑲╋紱闂佽鍎抽悘鍫ュ磻閹捐埖鍠嗛柛鏇ㄥ墰椤︺劑鎮楅崗澶婁壕闂佸綊妫跨粈浣虹不閺嶎厽鐓冮柛婵嗗閺嗙喓鐥幆褍鎮戝ǎ鍥э躬椤㈡稑顭ㄩ崘銊ょ帛缂?,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海顔夐梺閫涘嵆濞佳冣枔椤撶姷纾藉〒姘搐娴滄粎绱掓径濠勭Ш鐎殿喛顕ч埥澶愬閳哄倹娅囬梻浣瑰缁诲倸螞濞戔懞鍥Ω閳哄倵鎷?,"
                "INDEX ix_digital_project_attachments_project_id (project_id),"
                "INDEX ix_digital_project_attachments_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _table_exists(conn, "digital_project_outcomes"):
            await conn.execute(text(
                "CREATE TABLE digital_project_outcomes ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "construction_unit_id INT NOT NULL COMMENT '闂傚倸鍊峰ù鍥敋瑜嶉湁闁绘垼妫勭壕濠氭煥濠靛棭妲哥痪鎹愵潐缁绘繈妫冨☉姘叡缂佺偓宕樻慨銈夊箞閵娿儺娼ㄩ柍褜鍓熻矾闁稿瞼鍋涢弸浣糕攽閻樺弶澶勯柣鎾寸洴閺屾盯濡烽敐鍛闂佽绻嗛弲婵嬫儉椤忓牜鏁囨繛鎴灻兼竟鏇㈡⒒閸屾艾鈧绮堟笟鈧獮鏍敃閳锋碍妞介弫鍐焵椤掑嫸缍栨繝闈涱儏鎯熼悷婊冪箻閹矂骞橀崜浣癸紡闂佺粯顨呴悧濠囧箟?,"
                "project_name VARCHAR(200) NOT NULL COMMENT '濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖炴⒑缂佹ê鐏﹂柨姘亜閺囶澀鎲鹃柡灞稿墲瀵板嫮鈧綆浜炴导鍥偠濮橆厾绠為柡宀嬬稻閹棃鏁嶉崟顓熸闂備胶顭堟绋跨暦椤掑嫬鐓?,"
                "construction_outcome TEXT NULL COMMENT '闂傚倸鍊峰ù鍥敋瑜嶉湁闁绘垼妫勭壕濠氭煥濠靛棭妲哥痪鎹愵潐缁绘繈妫冨☉姘叡缂佺偓宕樻慨銈夊箞閵娿儺娼ㄩ柍褜鍓熻矾闁稿瞼鍋涢弸浣糕攽閻樺弶澶勯柣鎾寸洴閺屾盯濡烽敐鍛闂佽绻嗛弲婵堟閹烘鍋戦柛娑卞灣琚﹂梻浣告惈閻ジ宕伴弽顓炶摕闁搞儺鍓氶弲婵嬫煃瑜滈崜鐔兼偘椤斿槈鏃€鎷呴搹璇″晭?,"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗ù锝夋交閼板潡姊洪鈧粔瀵稿閸ф鐓忛柛顐ｇ箖婢跺嫰鏌￠崱妯肩煉闁哄瞼鍠栭幃婊兾熷ú缁樷挅濠电姵顔栭崰娑樷枍閺囥垹桅闁告洦鍨扮粻濠氭偣閾忕懓鍔嬮柣搴ㄧ畺濮婅櫣绮欓幐搴㈠闯闂佸摜濮甸悧鐘诲箖閿熺媭鏁冮柨鏇楀亾闁绘劕锕弻鏇熺節韫囨洜鏆犵紒鐐緲缁夌數鎹?,"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠Χ閸屾矮澹曞┑顔矫畷顒勫储鐎电硶鍋撶憴鍕妞ゎ偄顦遍埀顒勬涧閵堢顕ｉ崼鏇炵闁绘ê鐏氬В搴㈢節閻㈤潧浠﹂柟绋款煼瀹曟椽宕橀鑲╋紱闂佽鍎抽悘鍫ュ磻閹捐埖鍠嗛柛鏇ㄥ墰椤︺劑鎮楅崗澶婁壕闂佸綊妫跨粈浣虹不閺嶎厽鐓冮柛婵嗗閺嗙喓鐥幆褍鎮戝ǎ鍥э躬椤㈡稑顭ㄩ崘銊ょ帛缂?,"
                "created_by BIGINT NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海鐣鹃悷婊勭矒瀹曠敻鎮㈤幖鐐扮盎闂佸啿鎼€氼剟鎯冮搹鍦＜閺夊牄鍔屽ù顕€鏌涢埡浣割伃鐎规洘锕㈤垾锕傚箣閻愭惌妯?,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海顔夐梺閫涘嵆濞佳冣枔椤撶姷纾藉〒姘搐娴滄粎绱掓径濠勭Ш鐎殿喛顕ч埥澶愬閳哄倹娅囬梻浣瑰缁诲倸螞濞戔懞鍥Ω閳哄倵鎷?,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠煕濮橆厽銇濆┑陇鍩栧鍕偓锝庝簷濡叉劙姊绘笟鈧褑澧濋梺鍝勬噺閻╊垶骞忛幋锔藉亜閻忓繋鐒﹂弬鈧梻浣虹帛閿氱€殿喖鐖奸獮鏍箛椤斿墽锛滃銈嗗姂閸ㄧ粯鏅ラ梻浣告惈閺堫剟鎯勯鐐偓渚€寮撮姀鈩冩珳闂佺硶鍓濋悷顖毼ｆ导瀛樷拻?,"
                "INDEX ix_digital_project_outcomes_unit_id (construction_unit_id),"
                "INDEX ix_digital_project_outcomes_sort_order (sort_order),"
                "INDEX ix_digital_project_outcomes_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _table_exists(conn, "digital_project_outcome_attachments"):
            await conn.execute(text(
                "CREATE TABLE digital_project_outcome_attachments ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "outcome_id BIGINT NOT NULL COMMENT '闂傚倸鍊峰ù鍥敋瑜嶉湁闁绘垼妫勭壕濠氭煥濠靛棭妲哥痪鎹愵潐缁绘繈妫冨☉姘叡缂佺偓宕樻慨銈夊箞閵娿儺娼ㄩ柍褜鍓熻矾闁稿瞼鍋涢弸浣糕攽閻樺弶澶勯柣鎾寸洴閺屾盯濡烽敐鍛闂佽绻嗛弲婵堟閹烘鍋戦柛娑卞灣琚﹂梻浣告惈閻ジ宕伴弽顓炶摕闁搞儺鍓氶弲婵嬫煃瑜滈崜鐔兼偘椤斿槈鏃€鎷呴搹璇″晭闂備礁鎲℃笟妤呭储妤ｅ啫纭€婵?,"
                "file_name VARCHAR(255) NOT NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫鎾绘偐椤愮喎浜鹃柨鏇炲€搁悙濠冦亜閹哄棗浜剧紓浣瑰姈椤ㄥ﹪鐛弽顓炵妞ゆ挾濮寸敮銊х磽閸屾氨校闁绘濞€瀵鎮㈤崗鐓庝罕闂佸壊鍋嗛崰鎾诲礄閳ユ枼鏀介柍钘夋娴滄繈鏌ㄩ弴妯虹伈鐎殿喛顕ч埥澶愬閻樻牓鍔嶉妵鍕冀椤愵澀娌銈呴缁夋挳鈥旈崘顔嘉ч柛鈩冾殔椤牏绱撴笟鍥ф灍闁荤啿鏅涢?,"
                "file_path VARCHAR(500) NOT NULL COMMENT '闂傚倸鍊搁崐宄懊归崶顒夋晪鐟滃繘鍩€椤掍胶鈻撻柡鍛箘閸掓帒鈻庨幘宕囶唺濠德板€撻悞锕€鈻嶉弮鍫熲拻闁稿本鐟ㄩ崗灞俱亜椤撶偟澧︽い銏＄墵瀹曘劑顢涘鍛帬闂備礁澹婇崑鍛洪弽顐や笉闁哄被鍎查悡鏇㈡煛閸ャ儱濡奸柣蹇涗憾閺屸剝鎷呴崫銉愶綁鏌熸笟鍨閾伙絽顭块崜渚囩劸闁诡垰鐗撳?,"
                "file_type VARCHAR(20) NOT NULL COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈡晝閳ь剛澹曢崷顓犵＜閻庯綆鍋撶槐鈺傜箾瀹割喕绨奸柡鍛叀閺屾稑鈽夐崣妯煎嚬闂佽楠搁…宄邦潖濞差亝顥堟繛鎴炴皑閻ゅ嫰姊虹粙鍖℃敾婵炲弶绮庨崚鎺撶節濮橆儵銊╂煃閸濆嫬鈧宕㈤幘缁樼厸濠㈣泛鑻禒锕€鈹戦娆戠煓鐎规洘顨堟禒锕傚礈瑜忛鏇㈡⒑缁嬭法绠伴柛姘儔钘熼柛顐犲劜閻?,"
                "file_size BIGINT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈡晝閳ь剛澹曢崷顓犵＜閻庯綆鍋撶槐鈺傜箾瀹割喕绨奸柡鍛叀閺屾稑鈽夐崣妯煎嚬闂佽楠搁…宄邦潖濞差亝顥堟繛鎴炴皑閻ｉ箖姊洪柅鐐茶嫰婢ь喚鐥紒銏犲箻缂侇噯缍侀幃娆撴倻濡桨鐢绘繝鐢靛Т閿曘倝宕悧鍫熸珡闂?,"
                "sort_order INT NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗ù锝夋交閼板潡姊洪鈧粔瀵稿閸ф鐓忛柛顐ｇ箖婢跺嫰鏌￠崱妯肩煉闁哄瞼鍠栭幃婊兾熷ú缁樷挅濠电姵顔栭崰娑樷枍閺囥垹桅闁告洦鍨扮粻濠氭偣閾忕懓鍔嬮柣搴ㄧ畺濮婅櫣绮欓幐搴㈠闯闂佸摜濮甸悧鐘诲箖閿熺媭鏁冮柨鏇楀亾闁绘劕锕弻鏇熺節韫囨洜鏆犵紒鐐緲缁夌數鎹?,"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偞鐗犻、鏇㈠Χ閸屾矮澹曞┑顔矫畷顒勫储鐎电硶鍋撶憴鍕妞ゎ偄顦遍埀顒勬涧閵堢顕ｉ崼鏇炵闁绘ê鐏氬В搴㈢節閻㈤潧浠﹂柟绋款煼瀹曟椽宕橀鑲╋紱闂佽鍎抽悘鍫ュ磻閹捐埖鍠嗛柛鏇ㄥ墰椤︺劑鎮楅崗澶婁壕闂佸綊妫跨粈浣虹不閺嶎厽鐓冮柛婵嗗閺嗙喓鐥幆褍鎮戝ǎ鍥э躬椤㈡稑顭ㄩ崘銊ょ帛缂?,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '闂傚倸鍊搁崐鎼佸磹妞嬪海鐭嗗〒姘ｅ亾妤犵偛顦甸弫宥夊礋椤掍焦顔囨繝寰锋澘鈧洟宕导瀛樺剹婵炲棙鎸婚悡娆撴倵閻㈡鐒鹃崯鍝ョ磼閹冪稏缂侇喗鐟╁濠氭偄閻撳海顔夐梺閫涘嵆濞佳冣枔椤撶姷纾藉〒姘搐娴滄粎绱掓径濠勭Ш鐎殿喛顕ч埥澶愬閳哄倹娅囬梻浣瑰缁诲倸螞濞戔懞鍥Ω閳哄倵鎷?,"
                "INDEX ix_digital_project_outcome_attachments_outcome_id (outcome_id),"
                "INDEX ix_digital_project_outcome_attachments_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        digital_permissions = (
            ("Digital projects", "digital_project:view", "menu", None, 8),
            ("Create project", "digital_project:create", "button", "digital_project:view", 1),
            ("Edit project", "digital_project:update", "button", "digital_project:view", 2),
            ("Delete project", "digital_project:delete", "button", "digital_project:view", 3),
            ("Sort projects", "digital_project:sort", "button", "digital_project:view", 4),
            ("Project attachments", "digital_project:attachment", "button", "digital_project:view", 5),
            ("Project outcomes", "digital_project_outcome:view", "menu", "digital_project:view", 6),
            ("Create outcome", "digital_project_outcome:create", "button", "digital_project_outcome:view", 1),
            ("Edit outcome", "digital_project_outcome:update", "button", "digital_project_outcome:view", 2),
            ("Delete outcome", "digital_project_outcome:delete", "button", "digital_project_outcome:view", 3),
            ("Sort outcomes", "digital_project_outcome:sort", "button", "digital_project_outcome:view", 4),
            ("Outcome attachments", "digital_project_outcome:attachment", "button", "digital_project_outcome:view", 5),
        )
        for name, code, permission_type, parent_code, sort_order in digital_permissions:
            await conn.execute(text(
                "INSERT INTO permissions (name, code, type, parent_id, sort_order) "
                "SELECT :name, :code, :permission_type, parent.id, :sort_order "
                "FROM (SELECT 1) seed LEFT JOIN permissions parent ON parent.code = :parent_code "
                "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = :code)"
            ), {
                "name": name,
                "code": code,
                "permission_type": permission_type,
                "parent_code": parent_code,
                "sort_order": sort_order,
            })
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON (p.code LIKE 'digital_project:%' OR p.code LIKE 'digital_project_outcome:%') "
            "WHERE r.code = 'admin'"
        ))
        dictionary_permissions = (
            ("Dictionary", "dictionary:manage", "menu", None, 7),
            ("Work types", "work_type:manage", "button", "dictionary:manage", 1),
        )
        for name, code, permission_type, parent_code, sort_order in dictionary_permissions:
            await conn.execute(text(
                "INSERT INTO permissions (name, code, type, parent_id, sort_order) "
                "SELECT :name, :code, :permission_type, parent.id, :sort_order "
                "FROM (SELECT 1) seed LEFT JOIN permissions parent ON parent.code = :parent_code "
                "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = :code)"
            ), {
                "name": name,
                "code": code,
                "permission_type": permission_type,
                "parent_code": parent_code,
                "sort_order": sort_order,
            })
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code IN ('dictionary:manage', 'work_type:manage') "
            "WHERE r.code = 'admin'"
        ))
        if not await _table_exists(conn, "python_learning_progress"):
            await conn.execute(text(
                "CREATE TABLE python_learning_progress ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "user_id BIGINT NOT NULL,"
                "current_level_id VARCHAR(80) NOT NULL DEFAULT 'pcc3-ch01-env-01',"
                "completed_level_ids TEXT NOT NULL,"
                "completed_count INT NOT NULL DEFAULT 0,"
                "total_xp INT NOT NULL DEFAULT 0,"
                "streak_days INT NOT NULL DEFAULT 0,"
                "last_completed_at DATETIME NULL,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
                "UNIQUE KEY uq_python_learning_progress_user_id (user_id),"
                "INDEX ix_python_learning_progress_user_id (user_id)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "python_learning_progress"):
            await conn.execute(text("ALTER TABLE python_learning_progress MODIFY COLUMN current_level_id VARCHAR(80) NOT NULL DEFAULT 'pcc3-ch01-env-01'"))
        if not await _table_exists(conn, "python_learning_attempts"):
            await conn.execute(text(
                "CREATE TABLE python_learning_attempts ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "user_id BIGINT NOT NULL,"
                "level_id VARCHAR(80) NOT NULL,"
                "submitted_answer TEXT NOT NULL,"
                "is_correct TINYINT(1) NOT NULL DEFAULT 0,"
                "score INT NOT NULL DEFAULT 0,"
                "duration_seconds INT NOT NULL DEFAULT 0,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "INDEX ix_python_learning_attempts_user_id (user_id),"
                "INDEX ix_python_learning_attempts_level_id (level_id),"
                "INDEX ix_python_learning_attempts_created_at (created_at)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "python_learning_attempts"):
            await conn.execute(text("ALTER TABLE python_learning_attempts MODIFY COLUMN level_id VARCHAR(80) NOT NULL"))
        python_learning_permissions = (("Python learning", "python_learning:view", "menu", None, 9),)
        for name, code, permission_type, parent_code, sort_order in python_learning_permissions:
            await conn.execute(text(
                "INSERT INTO permissions (name, code, type, parent_id, sort_order) "
                "SELECT :name, :code, :permission_type, parent.id, :sort_order "
                "FROM (SELECT 1) seed LEFT JOIN permissions parent ON parent.code = :parent_code "
                "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = :code)"
            ), {
                "name": name,
                "code": code,
                "permission_type": permission_type,
                "parent_code": parent_code,
                "sort_order": sort_order,
            })
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code = 'python_learning:view' "
            "WHERE r.code = 'admin'"
        ))
        if not await _table_exists(conn, "python_focus_settings"):
            await conn.execute(text(
                "CREATE TABLE python_focus_settings ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "user_id BIGINT NOT NULL,"
                "started_on DATE NOT NULL,"
                "reminder_time VARCHAR(5) NOT NULL DEFAULT '20:00',"
                "notifications_enabled TINYINT(1) NOT NULL DEFAULT 1,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
                "UNIQUE KEY uq_python_focus_settings_user_id (user_id),"
                "INDEX ix_python_focus_settings_user_id (user_id),"
                "CONSTRAINT fk_python_focus_settings_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "python_focus_settings") and not await _column_exists(conn, "python_focus_settings", "topic_options"):
            await conn.execute(text("ALTER TABLE python_focus_settings ADD COLUMN topic_options VARCHAR(2000) NOT NULL DEFAULT '[\"闂傚倸鍊搁崐鎼佸磹閻戣姤鍤勯柛鎾茬劍閸忔粓鏌涢锝嗙闁汇倝绠栭弻锝夊箛椤撶姰鍋為梺鍝勵儏缁夊綊寮婚妸銉㈡斀闁糕檧鏅滆倴闂備線鈧偛鑻崢鍝ョ磼閼镐絻澹橀柣锝囧厴婵℃悂鍩℃繝鍐╂珫婵犵數鍋為崹鍫曗€﹂崶顏備汗閻庢稒眉缁诲棝鏌ｉ幇鍏哥盎闁逞屽墯閻楃娀鐛幇顓滃亝闁告劑鍔庨悰銉╂⒑鐟欏嫬绀冩い鏇嗗棛绠芥繝?, \"闂傚倸鍊搁崐鎼佸磹瀹勬噴褰掑炊瑜滃ù鏍煏婵炵偓娅嗛柛銈呭閺屻倗绮欑捄銊ょ驳濠电偛鎳愭慨鍨┍婵犲洤围闁稿本鐭竟鏇㈡⒒娴ｉ涓茬紒韫矙閹ê顫濈捄铏诡唵闂佸憡绋戦悺銊╁箚閻愮儤鐓曢柨鏃囶嚙瀵法绱掓潏銊у弨婵﹦绮幏鍛驳鐎ｎ偆绉烽梻浣侯焾鐎涒晜绻涙繝鍥モ偓浣割潩妫版繃鏅ｉ梺闈涚箳婵兘宕濋敃鈧—鍐Χ閸℃鐟ㄩ梺绋匡工缂嶅﹨妫?, \"缂傚倸鍊搁崐鎼佸磹閹间礁纾归柣鎴ｅГ閸ゅ嫰鏌ょ粙璺ㄤ粵闁告瑥绻橀弻锝夊閳╁啫浠╅梺閫炲苯澧柛鐔告綑閻ｇ兘宕￠悙鈺傜€婚梺褰掑亰閸撴瑩鐛幋锔解拻濞达絽鎲￠崯鐐烘煙閸濄儱鍘撮柟铏殜瀹曟粍鎷呴崜鍙夘棥濠电娀娼ч崐鎼佸箟閿熺姵鍋傞柡鍥ュ灪閻撴瑩鏌℃径搴″姷閻庢矮鍗抽弻鐔兼惞椤愩垹顫岄柛妤呬憾閺?, \"濠电姷鏁告慨鐑姐€傞鐐潟闁哄洢鍨圭壕濠氭煙鏉堝墽鐣辩痪鎯х秺閺岋繝宕堕埡浣稿闂佸吋婢樺锟犲蓟濞戞鏃堝礃瑜忛梻顖氣攽閻愬弶鈻曞ù婊勭矌缁濡烽敂杞扮盎闂佸搫鍟崐褰掑吹閳ь剚绻涚€涙鐭掔紒鐘崇墵瀵鈽夐姀鈩冩珕闁荤姴娲﹁ぐ鍐不鐟欏嫮绠鹃悗鐢殿焾椤庢挾绱掗悩铏磳鐎殿喛顕ч埥澶愬閻樻牑鏅濋幉鍛婃償閵娿儳锛?]'"))
        if not await _table_exists(conn, "python_learning_topics"):
            await conn.execute(text(
                "CREATE TABLE python_learning_topics ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "name TEXT NOT NULL,"
                "is_deleted TINYINT(1) NOT NULL DEFAULT 0,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
                "INDEX ix_python_learning_topics_is_deleted (is_deleted)"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if await _table_exists(conn, "python_focus_sessions"):
            await conn.execute(text("ALTER TABLE python_focus_sessions MODIFY COLUMN topic TEXT NULL"))
        topic_rows = await conn.execute(text("SELECT topic_options FROM python_focus_settings WHERE topic_options IS NOT NULL"))
        migrated_topics = {"Syntax", "Data structures", "Algorithms", "Project practice"}
        for row in topic_rows:
            try:
                migrated_topics.update(item.strip() for item in json.loads(row[0]) if isinstance(item, str) and item.strip())
            except (TypeError, json.JSONDecodeError):
                continue
        for topic_name in migrated_topics:
            await conn.execute(text(
                "INSERT INTO python_learning_topics (name, is_deleted) "
                "SELECT :name, 0 WHERE NOT EXISTS ("
                "SELECT 1 FROM python_learning_topics WHERE name = :name)"
            ), {"name": topic_name})
        if not await _table_exists(conn, "python_focus_sessions"):
            await conn.execute(text(
                "CREATE TABLE python_focus_sessions ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "user_id BIGINT NOT NULL,"
                "study_date DATE NOT NULL,"
                "planned_seconds INT NOT NULL,"
                "accumulated_seconds INT NOT NULL DEFAULT 0,"
                "status VARCHAR(16) NOT NULL DEFAULT 'active',"
                "active_started_at DATETIME NULL,"
                "topic VARCHAR(100) NULL,"
                "reflection TEXT NULL,"
                "completed_at DATETIME NULL,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
                "INDEX ix_python_focus_sessions_user_date (user_id, study_date),"
                "INDEX ix_python_focus_sessions_user_status (user_id, status),"
                "CONSTRAINT fk_python_focus_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        await conn.execute(text("UPDATE todos SET task_no = CONCAT('RW-', DATE_FORMAT(COALESCE(created_at, NOW()), '%Y%m'), '-', LPAD(id, 4, '0')) WHERE task_no IS NULL"))
        if not await _table_exists(conn, "auth_sessions"):
            await conn.execute(text(
                "CREATE TABLE auth_sessions ("
                "id CHAR(36) NOT NULL PRIMARY KEY,"
                "family_id CHAR(36) NOT NULL,"
                "user_id BIGINT NOT NULL,"
                "token_hash CHAR(64) NOT NULL UNIQUE,"
                "expires_at DATETIME NOT NULL,"
                "revoked_at DATETIME NULL,"
                "rotated_to_id CHAR(36) NULL,"
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,"
                "last_used_at DATETIME NULL,"
                "ip_address VARCHAR(64) NULL,"
                "user_agent VARCHAR(512) NULL,"
                "INDEX ix_auth_sessions_family_id (family_id),"
                "INDEX ix_auth_sessions_user_id (user_id),"
                "CONSTRAINT fk_auth_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _table_exists(conn, "personal_plan_items"):
            await conn.execute(text(
                "CREATE TABLE personal_plan_items ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "user_id BIGINT NOT NULL,"
                "plan_date DATE NOT NULL,"
                "content TEXT NOT NULL,"
                "todo_id BIGINT NULL,"
                "is_completed TINYINT(1) NOT NULL DEFAULT 0,"
                "sort_order INT NOT NULL DEFAULT 0,"
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,"
                "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
                "INDEX ix_personal_plan_items_user_date (user_id, plan_date),"
                "INDEX ix_personal_plan_items_todo_id (todo_id),"
                "CONSTRAINT fk_personal_plan_items_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _table_exists(conn, "personal_plan_operation_logs"):
            await conn.execute(text(
                "CREATE TABLE personal_plan_operation_logs ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "plan_item_id BIGINT NULL,"
                "operator_id BIGINT NOT NULL,"
                "action VARCHAR(32) NOT NULL,"
                "before_text TEXT NULL,"
                "after_text TEXT NULL,"
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,"
                "INDEX ix_personal_plan_operation_logs_item (plan_item_id),"
                "INDEX ix_personal_plan_operation_logs_operator (operator_id),"
                "CONSTRAINT fk_personal_plan_logs_item FOREIGN KEY (plan_item_id) REFERENCES personal_plan_items(id) ON DELETE SET NULL,"
                "CONSTRAINT fk_personal_plan_logs_operator FOREIGN KEY (operator_id) REFERENCES users(id) ON DELETE CASCADE"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        personal_plan_permissions = (
            ("Personal plans", "personal_plan:view", "menu", None, 10),
            ("Manage personal plans", "personal_plan:manage", "button", "personal_plan:view", 1),
        )
        for name, code, permission_type, parent_code, sort_order in personal_plan_permissions:
            await conn.execute(text(
                "INSERT INTO permissions (name, code, type, parent_id, sort_order) "
                "SELECT :name, :code, :permission_type, parent.id, :sort_order "
                "FROM (SELECT 1) seed LEFT JOIN permissions parent ON parent.code = :parent_code "
                "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = :code)"
            ), {"name": name, "code": code, "permission_type": permission_type, "parent_code": parent_code, "sort_order": sort_order})
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code LIKE 'personal_plan:%' "
            "WHERE r.code IN ('admin', 'user')"
        ))
        if not await _table_exists(conn, "memos"):
            await conn.execute(text(
                "CREATE TABLE memos ("
                "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
                "user_id BIGINT NOT NULL,"
                "content VARCHAR(1000) NOT NULL,"
                "is_pinned TINYINT(1) NOT NULL DEFAULT 0,"
                "is_completed TINYINT(1) NOT NULL DEFAULT 0,"
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,"
                "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
                "INDEX ix_memos_user_updated (user_id, updated_at),"
                "INDEX ix_memos_user_pinned (user_id, is_pinned),"
                "INDEX ix_memos_is_completed (is_completed),"
                "CONSTRAINT fk_memos_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
                ") DEFAULT CHARSET=utf8mb4"
            ))
        if not await _column_exists(conn, "memos", "is_completed"):
            await conn.execute(text(
                "ALTER TABLE memos ADD COLUMN is_completed TINYINT(1) NOT NULL DEFAULT 0, "
                "ADD INDEX ix_memos_is_completed (is_completed)"
            ))
        memo_permissions = (
            ("Memos", "memo:view", "menu", None, 11),
            ("Manage memos", "memo:manage", "button", "memo:view", 1),
        )
        for name, code, permission_type, parent_code, sort_order in memo_permissions:
            await conn.execute(text(
                "INSERT INTO permissions (name, code, type, parent_id, sort_order) "
                "SELECT :name, :code, :permission_type, parent.id, :sort_order "
                "FROM (SELECT 1) seed LEFT JOIN permissions parent ON parent.code = :parent_code "
                "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = :code)"
            ), {"name": name, "code": code, "permission_type": permission_type, "parent_code": parent_code, "sort_order": sort_order})
        await conn.execute(text(
            "INSERT IGNORE INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code LIKE 'memo:%' "
            "WHERE r.code IN ('admin', 'user')"
        ))
