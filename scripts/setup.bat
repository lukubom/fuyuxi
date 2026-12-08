@echo off
REM fuyuxi 一键环境安装 (Windows)
REM 用法: scripts\setup.bat           检查每一项依赖, 缺失的就提示安装
REM       scripts\setup.bat --check   只检查不安装, 缺失时退出码为 1
REM 规则: 有就用, 没有就装; Windows 上 Python 和 Go 没有可靠的静默安装,
REM       缺失时脚本只给出官方下载地址并退出, 由用户手动安装后重跑.
REM 任何一步失败都直接退出并报出失败的步骤名.
setlocal EnableDelayedExpansion
cd /d "%~dp0.."

set "CHECK_ONLY=0"
if "%~1"=="--check" set "CHECK_ONLY=1"
set "FAILED=0"

REM ---------- 1. Git (克隆用) ----------
where git >nul 2>&1
if %ERRORLEVEL%==0 (
  echo [OK]        git
) else (
  echo [MISSING]   git 未找到
  if "%CHECK_ONLY%"=="1" (
    set "FAILED=1"
  ) else (
    echo [FAILED]    git 未找到, 请手动安装: https://git-scm.com/downloads
    echo             装完重开终端, 再跑 scripts\setup.bat
    set "FAILED=1"
  )
)

REM ---------- 2. Python ^>= 3.9 (Flask 后端) ----------
where python >nul 2>&1
if %ERRORLEVEL%==0 (
  echo [OK]        python
  python --version
) else (
  echo [MISSING]   python 未找到
  if "%CHECK_ONLY%"=="1" (
    set "FAILED=1"
  ) else (
    echo [FAILED]    python 未找到, 请手动安装: https://www.python.org/downloads/
    echo             安装时勾选 Add Python to PATH, 装完重开终端再跑 scripts\setup.bat
    set "FAILED=1"
  )
)

REM ---------- 3. Go ^>= 1.21 (媒体服务, 必选; main.py 无 Go 时退出码 2) ----------
where go >nul 2>&1
if %ERRORLEVEL%==0 (
  echo [OK]        go
  go version
) else (
  echo [MISSING]   go 未找到
  if "%CHECK_ONLY%"=="1" (
    set "FAILED=1"
  ) else (
    echo [FAILED]    go 未找到, 请手动安装: https://go.dev/dl/
    echo             装完重开终端, 再跑 scripts\setup.bat
    set "FAILED=1"
  )
)

REM ---------- 4. Python 依赖 (虚拟环境 + requirements.txt) ----------
if "%CHECK_ONLY%"=="1" (
  if exist ".venv\Scripts\python.exe" (
    echo [OK]        .venv 已存在
  ) else (
    echo [MISSING]   .venv 不存在 ^(安装时会创建^)
    set "FAILED=1"
  )
  if exist "requirements.txt" echo [OK]        requirements.txt 已就绪
) else (
  if not exist ".venv" (
    python -m venv .venv
    if %ERRORLEVEL%==0 (
      echo [INSTALLED] 虚拟环境 .venv
    ) else (
      echo [FAILED]    创建虚拟环境失败
      set "FAILED=1"
    )
  ) else (
    echo [OK]        .venv 已存在
  )
  if "!FAILED!"=="0" (
    .venv\Scripts\pip install -q -r requirements.txt
    if !ERRORLEVEL!==0 (
      echo [INSTALLED] Python 依赖 ^(requirements.txt^)
    ) else (
      echo [FAILED]    pip install -r requirements.txt 失败
      set "FAILED=1"
    )
  )
)

REM ---------- 5. Go 构建验证 (证明工具链 + 模块可用) ----------
if "%CHECK_ONLY%"=="1" (
  if exist "go.mod" echo [OK]        go.mod 已就绪 ^(无外部依赖, 仅标准库^)
) else (
  if "!FAILED!"=="0" (
    go build -o bin\media-server .\cmd\media-server
    if !ERRORLEVEL!==0 (
      echo [OK]        go build .\cmd\media-server
    ) else (
      echo [FAILED]    go build .\cmd\media-server 失败
      set "FAILED=1"
    )
  )
)

REM ---------- 6. .env (不存在则从示例复制; 生产密钥需自行填) ----------
if exist ".env" (
  echo [OK]        .env 已存在
) else (
  if "%CHECK_ONLY%"=="1" (
    echo [MISSING]   .env 不存在 ^(安装时会从 .env.example 复制^)
    set "FAILED=1"
  ) else (
    copy .env.example .env >nul
    if !ERRORLEVEL!==0 (
      echo [INSTALLED] .env ^(已从 .env.example 复制, 生产环境请填真实 SECRET_KEY^)
    ) else (
      echo [FAILED]    .env 复制失败
      set "FAILED=1"
    )
  )
)

REM ---------- 汇总 ----------
if "!FAILED!"=="1" (
  echo setup 未完成: 上面标 [FAILED] / [MISSING] 的步骤需要处理.
  exit /b 1
)
if "%CHECK_ONLY%"=="1" (
  echo 环境检查通过: 全部依赖齐全.
) else (
  echo 环境就绪. 下一步: 激活虚拟环境 ^(.venv\Scripts\activate^), 再按 README.md 运行: python main.py
)
exit /b 0
