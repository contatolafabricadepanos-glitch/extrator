@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Extrator de Estampas - instalacao ===
where py >nul 2>nul
if errorlevel 1 (
  echo Python nao encontrado. Instale o Python 3.11 ou 3.12 em https://www.python.org/downloads/
  echo e marque "Add python.exe to PATH" na instalacao. Depois rode este arquivo de novo.
  pause
  exit /b 1
)
if not exist .venv (
  py -3 -m venv .venv || goto :falha
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt || goto :falha

if not exist ferramentas\realesrgan\realesrgan-ncnn-vulkan.exe (
  echo Baixando Real-ESRGAN - aumento de resolucao com IA...
  if not exist ferramentas mkdir ferramentas
  powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip' -OutFile 'ferramentas\realesrgan.zip'; Expand-Archive -Force 'ferramentas\realesrgan.zip' 'ferramentas\realesrgan'; Remove-Item 'ferramentas\realesrgan.zip'"
)

echo Baixando modelo de remocao de fundo (so na primeira vez)...
python -c "from nucleo.fundo import _sessao; _sessao('isnet-general-use')"

echo.
echo Instalacao concluida! Use iniciar.bat para abrir o programa.
pause
exit /b 0

:falha
echo.
echo Algo deu errado na instalacao. Veja a mensagem acima.
pause
exit /b 1
