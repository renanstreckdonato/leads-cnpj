@echo off
chcp 65001 >nul
title Leads CNPJ
cd /d "%~dp0"
rem O ambiente fica fora da pasta do programa para nao ser sincronizado nem copiado junto.
set "VENV=%LOCALAPPDATA%\leads-cnpj-venv"

where py >nul 2>nul
if errorlevel 1 goto :sem_python

if exist "%VENV%\Scripts\python.exe" goto :abrir
echo Preparando o programa pela primeira vez. Isso leva alguns minutos, aguarde...
py -3 -m venv "%VENV%"
if errorlevel 1 goto :python_manual
echo.
echo Nao consegui instalar o Python sozinho.
echo Baixe em https://www.python.org/downloads/ e instale com as opcoes padrao.
echo Depois abra o iniciar.bat de novo.
start "" https://www.python.org/downloads/
pause
exit /b 1

:erro
"%VENV%\Scripts\python.exe" -m pip install --quiet -r requirements.txt
if errorlevel 1 goto :python_manual
echo.
echo Nao consegui instalar o Python sozinho.
echo Baixe em https://www.python.org/downloads/ e instale com as opcoes padrao.
echo Depois abra o iniciar.bat de novo.
start "" https://www.python.org/downloads/
pause
exit /b 1

:erro

:abrir
echo.
echo O Leads CNPJ vai abrir no navegador.
echo Deixe esta janela aberta enquanto usa. Para encerrar, feche esta janela.
echo.
"%VENV%\Scripts\python.exe" -m streamlit run app.py --browser.gatherUsageStats false --server.showEmailPrompt false --server.address localhost --client.toolbarMode minimal
pause
exit /b 0

:sem_python
echo O Python nao esta instalado neste computador.
echo Pressione qualquer tecla para instalar agora. Precisa de internet.
pause >nul
winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
if errorlevel 1 goto :python_manual
echo.
echo Feche esta janela e abra o iniciar.bat de novo.
pause
exit /b 1

:python_manual
echo.
echo Nao consegui instalar o Python sozinho.
echo Baixe em https://www.python.org/downloads/ e instale com as opcoes padrao.
echo Depois abra o iniciar.bat de novo.
start "" https://www.python.org/downloads/
pause
exit /b 1

:erro
echo.
echo Nao consegui preparar o programa. Tire uma foto desta tela e abra um chamado em:
echo https://github.com/renanstreckdonato/leads-cnpj/issues
rmdir /s /q "%VENV%" 2>nul
pause
exit /b 1
