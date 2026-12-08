@echo off
rem Root launcher for the koikatsu-tools CLI.
rem Usage: kktools <command> [args...]   (run from any directory)
chcp 65001 >nul
setlocal
set PYTHONUTF8=1
pushd "%~dp0"
python -m kktools.cli %*
set "rc=%errorlevel%"
popd
exit /b %rc%
