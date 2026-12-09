"""Aumento de resolução para impressão.

Usa o Real-ESRGAN (ncnn-vulkan): roda em qualquer placa de vídeo
(NVIDIA, AMD, Intel) sem instalar CUDA. Se o executável não estiver
na pasta "ferramentas", cai para um método clássico (Lanczos + nitidez).

A transparência é preservada: o canal alfa é ampliado separadamente.
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

RAIZ = Path(__file__).resolve().parent.parent
PASTA_FERRAMENTAS = RAIZ / "ferramentas" / "realesrgan"

MODELOS = {
    "Arte / ilustração / estampa": "realesrgan-x4plus-anime",
    "Foto realista": "realesrgan-x4plus",
}

CM_POR_POLEGADA = 2.54


def executavel_esrgan() -> Path | None:
    nome = "realesrgan-ncnn-vulkan" + (".exe" if platform.system() == "Windows" else "")
    for p in [PASTA_FERRAMENTAS / nome, *PASTA_FERRAMENTAS.glob(f"*/{nome}")]:
        if p.exists():
            return p
    achado = shutil.which(nome)
    return Path(achado) if achado else None


def _esrgan_rgb(img: Image.Image, modelo: str) -> Image.Image | None:
    exe = executavel_esrgan()
    if exe is None:
        return None
    if platform.system() != "Windows":
        os.chmod(exe, 0o755)
    with tempfile.TemporaryDirectory() as tmp:
        ent, sai = Path(tmp) / "in.png", Path(tmp) / "out.png"
        img.convert("RGB").save(ent)
        cmd = [str(exe), "-i", str(ent), "-o", str(sai), "-n", modelo, "-s", "4",
               "-m", str(exe.parent / "models")]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=exe.parent)
        if r.returncode != 0 or not sai.exists():
            print("[aviso] Real-ESRGAN falhou, usando método clássico:", r.stderr[-400:])
            return None
        return Image.open(sai).convert("RGB")


def _classico(img: Image.Image, fator: int) -> Image.Image:
    g = img.resize((img.width * fator, img.height * fator), Image.LANCZOS)
    return g.filter(ImageFilter.UnsharpMask(radius=2, percent=80, threshold=2))


def ampliar_4x(img: Image.Image, modelo: str = "realesrgan-x4plus-anime") -> tuple[Image.Image, str]:
    """Amplia 4x. Retorna (imagem, método usado)."""
    tem_alfa = img.mode == "RGBA" and np.asarray(img)[..., 3].min() < 255
    rgb = img.convert("RGB")
    if tem_alfa:
        # Preenche o fundo transparente com a cor das bordas da arte, para
        # a IA não criar halo escuro/branco ao redor do desenho.
        rgba = np.asarray(img).astype(np.float32)
        a = rgba[..., 3:] / 255.0
        media = (rgba[..., :3] * a).sum((0, 1)) / max(a.sum(), 1)
        rgb = Image.fromarray((rgba[..., :3] * a + media * (1 - a)).astype(np.uint8))

    grande = _esrgan_rgb(rgb, modelo)
    metodo = "Real-ESRGAN (IA)"
    if grande is None:
        grande, metodo = _classico(rgb, 4), "Clássico (Lanczos)"

    if tem_alfa:
        alfa = img.getchannel("A")
        alfa_g = _esrgan_rgb(Image.merge("RGB", [alfa] * 3), modelo) if metodo.startswith("Real") else None
        alfa_g = alfa_g.convert("L") if alfa_g else alfa.resize(grande.size, Image.LANCZOS)
        if alfa_g.size != grande.size:
            alfa_g = alfa_g.resize(grande.size, Image.LANCZOS)
        grande = grande.convert("RGBA")
        grande.putalpha(alfa_g)
    return grande, metodo


def para_impressao(img: Image.Image, largura_cm: float | None = None, dpi: int = 300,
                   modelo: str = "realesrgan-x4plus-anime", fator_min: int = 1) -> tuple[Image.Image, str]:
    """Amplia até atingir a largura de impressão desejada no DPI pedido.

    largura_cm: largura final da estampa (ex.: 30 cm para A3 no peito).
                None = só amplia pelo fator_min (1, 2, 4, 8...).
    """
    if largura_cm:
        alvo_w = round(largura_cm / CM_POR_POLEGADA * dpi)
    else:
        alvo_w = img.width * max(fator_min, 1)

    atual, metodos = img, []
    while atual.width < alvo_w and atual.width * 4 <= 20000:
        atual, m = ampliar_4x(atual, modelo)
        metodos.append(m)
    if atual.width < alvo_w:  # limite de segurança de tamanho
        atual = atual.resize((alvo_w, round(atual.height * alvo_w / atual.width)), Image.LANCZOS)

    alvo_h = round(atual.height * alvo_w / atual.width)
    if atual.size != (alvo_w, alvo_h):
        atual = atual.resize((alvo_w, alvo_h), Image.LANCZOS)
    atual.info["dpi"] = (dpi, dpi)
    info = f"{atual.width}x{atual.height}px @ {dpi} DPI = " \
           f"{atual.width / dpi * CM_POR_POLEGADA:.1f} x {atual.height / dpi * CM_POR_POLEGADA:.1f} cm"
    if metodos:
        info += f" | método: {metodos[0]} ({len(metodos)} passada(s) 4x)"
    return atual, info
