@echo off
REM Windows spustenie
cd /d %~dp0..
python -m src.cli harvest
python -m src.cli serve
