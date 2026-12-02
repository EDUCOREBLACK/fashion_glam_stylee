@echo off
title Fashion Glam Stylee - Servidor
echo ==========================================
echo    Iniciando Fashion Glam Stylee...
echo ==========================================

:: Usar la carpeta donde esta este archivo (funciona en cualquier PC/ruta)
cd /d "%~dp0"

:: Crear entorno virtual si no existe
if not exist "venv\Scripts\python.exe" (
    echo Creando entorno virtual...
    python -m venv venv
    echo Instalando dependencias...
    venv\Scripts\python.exe -m pip install --timeout 8 --retries 2 -r requirements.txt
)

:: Esperar 3 segundos e iniciar el navegador de forma asincrona
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8000"

:: Activar entorno virtual e iniciar Django
echo Activando entorno virtual...
call venv\Scripts\activate.bat

echo Levantando servidor local...
python manage.py runserver

pause
