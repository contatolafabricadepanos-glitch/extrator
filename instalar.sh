#!/usr/bin/env bash
# Instalacao para macOS e Linux
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
if [ ! -d ferramentas/realesrgan ]; then
  case "$(uname)" in
    Darwin) zip=realesrgan-ncnn-vulkan-20220424-macos.zip ;;
    *)      zip=realesrgan-ncnn-vulkan-20220424-ubuntu.zip ;;
  esac
  mkdir -p ferramentas
  curl -L -o ferramentas/realesrgan.zip "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/$zip"
  unzip -o -q ferramentas/realesrgan.zip -d ferramentas/realesrgan
  rm ferramentas/realesrgan.zip
  chmod +x ferramentas/realesrgan/realesrgan-ncnn-vulkan || true
fi
python -c "from nucleo.fundo import _sessao; _sessao('isnet-general-use')"
echo "Pronto! Inicie com: ./iniciar.sh"
