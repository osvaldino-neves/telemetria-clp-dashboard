@echo off
title Sistema Supervisório SCADA - Iniciando...
color 0A

echo.
echo  ╔══════════════════════════════════════════════════════════╗
echo  ║   SISTEMA SUPERVISÓRIO SCADA - CLP Siemens Simulado     ║
echo  ║   Iniciando todos os componentes...                      ║
echo  ╚══════════════════════════════════════════════════════════╝
echo.

:: Verifica se o venv existe
if not exist ".venv\Scripts\activate.bat" (
    echo  [ERRO] Ambiente virtual .venv nao encontrado!
    echo  Execute primeiro: python -m venv .venv
    echo  Depois: .venv\Scripts\activate ^& pip install -r requirements.txt
    pause
    exit /b 1
)

echo  [1/3] Iniciando Servidor CLP Simulado ^(porta TCP 1102^)...
start "CLP Servidor - TCP:1102" cmd /k "title SERVIDOR CLP [TCP:1102] & color 0B & echo. & echo  Servidor CLP Siemens Simulado - TCP:1102 & echo  Pressione Ctrl+C para encerrar & echo. & .venv\Scripts\python.exe simulador_servidor_clp.py"

echo  Aguardando servidor inicializar...
timeout /t 3 /nobreak > nul

echo  [2/3] Iniciando Dashboard SCADA ^(porta 8501^)...
start "Dashboard SCADA - :8501" cmd /k "title DASHBOARD SCADA [:8501] & color 0E & echo. & echo  Dashboard SCADA - http://localhost:8501 & echo  Configure IP=127.0.0.1 na sidebar e clique Conectar & echo. & .venv\Scripts\streamlit.exe run app.py --server.port 8501 --server.headless true"

echo  Aguardando dashboard carregar...
timeout /t 4 /nobreak > nul

echo  [3/3] Iniciando Painel de Controle do Simulador ^(porta 8502^)...
start "Painel de Controle - :8502" cmd /k "title PAINEL CONTROLE [:8502] & color 0D & echo. & echo  Painel de Controle - http://localhost:8502 & echo. & .venv\Scripts\streamlit.exe run controle_simulador.py --server.port 8502 --server.headless true"

timeout /t 3 /nobreak > nul

echo.
echo  ╔══════════════════════════════════════════════════════════╗
echo  ║   ✅ TODOS OS COMPONENTES INICIADOS!                     ║
echo  ╠══════════════════════════════════════════════════════════╣
echo  ║                                                          ║
echo  ║   Terminal 1: Servidor CLP   (TCP:1102)                 ║
echo  ║   Terminal 2: Dashboard SCADA → http://localhost:8501    ║
echo  ║   Terminal 3: Painel Controle → http://localhost:8502    ║
echo  ║                                                          ║
echo  ║   No Dashboard: IP=127.0.0.1 → Clicar em "Conectar"    ║
echo  ║                                                          ║
echo  ╚══════════════════════════════════════════════════════════╝
echo.

:: Abre os dois dashboards no navegador padrão
timeout /t 2 /nobreak > nul
start http://localhost:8501
timeout /t 1 /nobreak > nul
start http://localhost:8502

echo  Pressione qualquer tecla para fechar esta janela...
pause > nul
