# Windows 本地启动

## 一键启动前后端

双击项目根目录的 `start.bat`。脚本会检查项目 Python、前端依赖和端口，然后分别打开前后端窗口。已通过检查的运行中服务会直接复用。两端就绪后显示访问地址：http://127.0.0.1:5173/ 。

运行期间保留服务窗口；停止时在各服务窗口按 `Ctrl+C`。启动失败时窗口会保留错误信息。脚本不自动安装依赖，项目 `.venv` 当前仍依赖 `D:\ProgramData\anaconda3`，不能直接删除该目录。

仅检查环境、不启动服务：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File D:/todo-app/scripts/start-all.ps1 -CheckOnly
```

## 分别启动

分别在两个 PowerShell 终端执行（脚本会自动切换到正确目录）：

```powershell
& D:/todo-app/scripts/start-backend.ps1
```

```powershell
& D:/todo-app/scripts/start-frontend.ps1
```

前端地址：http://127.0.0.1:5173/ 。后端健康检查：http://127.0.0.1:8000/health 。前端通过 Vite 的 `/api` 代理访问后端，因此需要同时启动两个服务。5173 端口被占用时，先确认是否已经有前端服务运行。

后端使用项目 `.venv/Scripts/python.exe`，IDE 也应选择此解释器。本机 `python` 命令当前指向 WindowsApps 占位程序；`py` 默认选择未安装项目依赖的 Python 3.14，均不能直接作为本项目的启动命令。

重建环境时，使用本机已安装的 Python 3.12 创建虚拟环境，然后安装依赖：

```powershell
Set-Location D:/todo-app
& D:/ProgramData/anaconda3/python.exe -m venv .venv
& ./.venv/Scripts/python.exe -m pip install -r requirements.txt -r requirements-dev.txt
Set-Location frontend
npm.cmd ci
```

其他机器应将上述 Python 路径替换为实际安装位置。后端读取项目根目录 `.env`，启动前需确保 MySQL 服务正常、数据库配置正确。

Word/Excel 转 PDF 需要 Windows 上安装 Microsoft Word、Excel 或支持 COM 自动化的 WPS，并在项目虚拟环境安装 `pywin32`（已包含在 `requirements.txt`）。安装 WPS 时优先使用其原生 COM 组件，避免 Office 兼容别名启动失败。出现转换失败时，检查 `logs/app.log` 中的 `PDF conversion failed` 错误。PDF 加密和 PDF 转 Word 不依赖 Office。
