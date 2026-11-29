@echo off
rem Daedalus Lab: sobe o banco (Docker), inicia a API e abre a tela numa janela propria.
rem Duplo clique para abrir. Requisitos: Docker Desktop aberto e as bibliotecas de projeto\dev\requirements.txt instaladas.
chcp 65001 >nul
cd /d "%~dp0projeto\container"
docker compose -f ambiente-docker.yml --env-file env up -d
if errorlevel 1 (
  echo Nao foi possivel subir o banco. Verifique se o Docker Desktop esta aberto.
  pause
  exit /b 1
)
cd /d "%~dp0projeto\dev"
python app_desktop.py
if errorlevel 1 pause
