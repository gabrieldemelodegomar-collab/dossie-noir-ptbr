@echo off
rem Compila gps\src\dllmain.cpp -> gps\bin\dinput8.dll (x86, mesma arquitetura do LANoire.exe)
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
cd /d "%~dp0"
if not exist ..\bin mkdir ..\bin
cl /nologo /O2 /MT /LD dllmain.cpp /Fe:..\bin\dinput8.dll /Fo:..\bin\ user32.lib kernel32.lib d3d9.lib /link /DEF:dinput8.def
