@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo [错误] 未检测到 Python，请先安装 Python 3.9+ 并勾选 "Add to PATH" 后重试。
  pause
  exit /b 1
)
python --version >nul 2>nul
if errorlevel 1 (
  echo [错误] 检测到的是 Windows 商店的 Python 占位程序，不是真正的 Python。
  echo 请前往 https://www.python.org/downloads/ 安装，并勾选 "Add python.exe to PATH"。
  echo 安装后建议执行以下命令禁用商店占位程序：
  echo   关闭 "应用执行别名" 中的 python.exe 两项（设置 -^> 应用 -^> 高级应用设置）
  pause
  exit /b 1
)
if not exist ".venv" (
  echo [初始化] 正在创建虚拟环境...
  python -m venv .venv
)
call ".venv\Scripts\activate.bat"
echo [依赖] 正在检查/安装依赖...
pip install -r requirements.txt -q
echo [浏览器] 正在确保 Chromium 就绪（首次下载约需几分钟，之后秒过）...
playwright install chromium
echo.
echo ========================================
echo   火花守护者已启动: http://127.0.0.1:8517
echo   请勿关闭本窗口（关闭即停止服务）
echo ========================================
start "" "http://127.0.0.1:8517"
python -m app.main
pause
