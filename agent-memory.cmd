@echo off
rem project-memory-kit launcher
python "%~dp0memory.py" %*
exit /b %errorlevel%
