@echo off
title Sincronizando com o GitHub...
color 0B
echo.
echo  ======================================================
echo   Sincronizando as correcoes do CLP com o GitHub
echo  ======================================================
echo.

:: Verifica se é um repositório git
if not exist ".git" (
    echo [AVISO] Este diretorio ainda nao e um repositorio Git.
    echo Iniciando git init...
    git init
    echo.
    set /p "repo_url=Digite a URL do repositorio remoto (ex: https://github.com/seu-usuario/telemetria-clp.git) ou aperte ENTER para pular: "
    if not "%repo_url%"=="" (
        git remote add origin "%repo_url%"
    )
)

echo [1/3] Adicionando arquivos (git add .)...
git add .

echo.
echo [2/3] Criando commit...
git commit -m "feat: Correcao do buffer de memoria do Snap7 Server e UI do Painel modernizada"

echo.
echo [3/3] Enviando para o GitHub (git push)...
git push origin main || git push origin master || git push

echo.
echo  ======================================================
echo   Sincronizacao concluida!
echo  ======================================================
pause
