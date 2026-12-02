@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist "tools\cloudflared.exe" (
    echo No se encuentra tools\cloudflared.exe
    echo Descárgalo desde https://github.com/cloudflare/cloudflared/releases
    echo y guárdalo en tools\cloudflared.exe
    pause
    exit /b 1
)

echo ========================================
echo  Fashion Glam Stylee - Tunel Cloudflare
echo ========================================
echo.
echo Tienda local: http://localhost:8080
echo Panel:        http://localhost:8080/panel/
echo.
echo Iniciando túnel rápido (URL efímera) hacia http://localhost:8080
echo Se mostrará la URL pública https://*.trycloudflare.com
echo.
echo Para detenerlo: cierra esta ventana o pulsa Ctrl+C
echo ========================================
echo.

tools\cloudflared.exe tunnel --url http://localhost:8080 --no-autoupdate
