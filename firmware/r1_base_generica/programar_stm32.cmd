@echo off
rem v1.4.135: base generica 4.9 del STM32 de la R1 (HW 3.0), una tarjeta tras otra por J-Link.
cd /d "%~dp0"
python programar_stm32.py %*
pause
