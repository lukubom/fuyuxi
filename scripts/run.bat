@echo off
REM fuyuxi 一键启动脚本 (Windows)
REM 用法: 双击或在 cmd 中执行 scripts\run.bat
REM 作用: 建 venv (如无) -> 装依赖 -> 补 .env (如无) -> python main.py
cd /d %~dp0..
if not exist .venv (
  echo [run] creating venv...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
echo [run] installing dependencies...
pip install -q -r requirements.txt
if not exist .env (
  echo [run] .env not found, copying from .env.example
  copy .env.example .env
)
echo [run] starting fuyuxi...
python main.py
