@echo off
"%~dp0.venv\Scripts\python.exe" -c "import sys; sys.path.insert(0,sys.argv.pop(1)); from studio3d.__main__ import main; sys.exit(main())" "%~dp0." %*
exit /b %errorlevel%
