# 本地 WPS 打开附件

进度日志、子日志、已完成日志及全文搜索结果中的 Office/PDF 附件新增“用 WPS 打开”。在线预览和下载继续保留。第一版只打开本地副本，不自动回传编辑，也不修改服务器原件。

## 使用

点击“用 WPS 打开”，从引导弹窗下载 Windows 辅助程序 ZIP，解压后运行 Install.cmd。安装只对当前 Windows 用户注册 `todo-wps` 协议，不需管理员权限或安装 Python。不修改系统默认文档打开方式。

填写弹窗中显示的系统源地址（包括协议和端口，不含页面路径）。安装程序寻找 WPS，找不到时手动选择已安装的 wps.exe。随后点击“已安装，打开 WPS”，允许浏览器启动本地程序。每台使用电脑安装一次；网站源地址或 WPS 路径变化时重新安装。

如果企业策略禁止脚本运行，交由管理员审批，仍可使用常规下载。程序不会修改系统执行策略。使用 HTTPS 的站点必须有本机信任的证书，不绕过证书验证。

支持 doc/docx、xls/xlsx、ppt/pptx、pdf，单文件最多 200 MB。WPS 启动和格式支持仍取决于本机安装版本；浏览器只能发起请求，无法确认启动成功。

本地副本位于 `%LOCALAPPDATA%\TodoWps\Files`，每次打开独立保存，不覆盖之前的编辑；清理请由用户按需进行。卸载运行 Uninstall.ps1，只取消该协议关联并保留本地副本。

## 部署和验证

先执行 `.venv/Scripts/python.exe scripts/build_wps_helper.py` 生成 `frontend/public/native-wps-helper.zip`，再运行前端构建。更新后端并重启后，新的 `/api/v1/native-open` 路由才可使用。辅助程序不需要安装在服务器上。

签发凭证需要现有登录认证，绑定用户、任务、日志、附件，120 秒内有效；有效期内允许重试，不是一次性票据。下载时再次检查账号状态和任务访问权限。票据通过专用请求头发送，不作为 URL 查询参数记录，也不能用来访问其他业务接口。

辅助程序只从安装时配置的源地址下载，不跟随重定向，不接受可执行文件扩展名或外部程序路径；保留下载文件的 Windows 安全区域标记。自定义协议的参数只作为数据解析，不求值为命令。

参考：[Windows URI 应用启动机制](https://learn.microsoft.com/en-us/windows/apps/develop/launch/launch-default-app)。

自动检查：`python -m pytest tests/test_native_open.py`、前端构建和搜索回归测试。人工联调：在已安装辅助程序的 Windows 浏览器内，对主日志、子日志、已完成日志和搜索结果分别打开 Office/PDF 附件，确认 WPS 启动、中文文件名正常、原文件无变化；禁用账号或撤销权限后旧票据应被拒绝。
