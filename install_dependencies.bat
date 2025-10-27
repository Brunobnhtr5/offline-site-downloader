@echo off
echo ========================================
echo INSTALADOR RAPIDO - OFFLINE DOWNLOADER
echo ========================================
echo.
echo Instalando dependencias necessarias...
echo.

REM Verificar se Python esta instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo ERRO: Python nao encontrado!
    echo Instale Python primeiro: https://python.org
    pause
    exit /b 1
)

REM Verificar se pip esta instalado
pip --version >nul 2>&1
if errorlevel 1 (
    echo ERRO: pip nao encontrado!
    echo Instale pip primeiro
    pause
    exit /b 1
)

echo Python encontrado!
echo.

REM Instalar dependencias essenciais
echo Instalando bibliotecas essenciais...
pip install requests aiohttp aiofiles beautifulsoup4 lxml flask tqdm colorama pillow psutil loguru rich httpx

if errorlevel 1 (
    echo.
    echo ERRO na instalacao das bibliotecas essenciais!
    echo Tentando instalar via requirements.txt...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo ERRO: Falha na instalacao via requirements.txt
        pause
        exit /b 1
    )
)

echo.
echo ========================================
echo INSTALACAO CONCLUIDA COM SUCESSO!
echo ========================================
echo.
echo Proximos passos:
echo 1. Execute: python fix_dynamic_site.py --root downloaded_site/downloaded --cache-dir downloaded_site/api_cache
echo 2. Acesse: http://localhost:8000
echo 3. O site deve funcionar corretamente!
echo.
pause
