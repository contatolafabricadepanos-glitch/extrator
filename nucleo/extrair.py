"""Tira a estampa de uma foto de camiseta / mockup.

Dois modos:
- IA generativa (Google Gemini): "desamassa" a estampa, tira dobras, sombra,
  textura do tecido e perspectiva, e devolve a arte chapada num fundo liso.
  Depois o fundo liso é removido por cor, preservando os detalhes internos.
- Local (sem internet): você marca os 4 cantos da estampa na foto; o programa
  endireita a perspectiva e remove o fundo.
"""
from __future__ import annotations

import io
import json
import os
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .fundo import aparar, remover_fundo_cor

RAIZ = Path(__file__).resolve().parent.parent
ARQ_CONFIG = RAIZ / "config.json"

MODELOS_GEMINI = [
    "gemini-2.5-flash-image",       # rápido e barato
    "gemini-3-pro-image-preview",   # máxima fidelidade, aceita saída 4K
]

FUNDOS = {
    "Verde chroma (recomendado)": ("pure chroma-key green #00FF00", (0, 255, 0)),
    "Branco": ("pure white #FFFFFF", (255, 255, 255)),
    "Preto": ("pure black #000000", (0, 0, 0)),
    "Magenta": ("pure magenta #FF00FF", (255, 0, 255)),
}

PROMPT = """You are a prepress specialist for a t-shirt printing company.
The image shows a printed garment, mockup or product photo. Extract ONLY the printed
artwork (the design/estampa) and recreate it as a clean, flat, print-ready file:

- Front-facing and flat: remove perspective, fabric folds, wrinkles, stretching and curvature.
- Remove fabric texture, lighting, shadows, highlights, reflections and any garment parts.
- Keep the design 100% faithful: same composition, colors, proportions, text spelling,
  fonts, line weights and every small detail. Do NOT invent, add, restyle or "improve" elements.
- Text must be sharp and spelled exactly as in the original.
- Fill everything that is not part of the artwork with a single flat solid {fundo},
  edge to edge, with no gradient, shadow, border or frame.
- Center the artwork with a small even margin. Output only the image.
{extra}"""


def carregar_chave() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    if ARQ_CONFIG.exists():
        return json.loads(ARQ_CONFIG.read_text(encoding="utf-8")).get("gemini_api_key", "")
    return ""


def salvar_chave(chave: str) -> None:
    cfg = json.loads(ARQ_CONFIG.read_text(encoding="utf-8")) if ARQ_CONFIG.exists() else {}
    cfg["gemini_api_key"] = chave.strip()
    ARQ_CONFIG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def _preparar(img: Image.Image, lado_max: int = 2048) -> Image.Image:
    img = img.convert("RGB")
    if max(img.size) > lado_max:
        img.thumbnail((lado_max, lado_max), Image.LANCZOS)
    return img


def extrair_com_ia(img: Image.Image, chave: str, modelo: str = MODELOS_GEMINI[0],
                   fundo: str = "Verde chroma (recomendado)", instrucao_extra: str = "",
                   transparente: bool = True, tolerancia: int = 60) -> tuple[Image.Image, Image.Image]:
    """Retorna (arte no fundo liso, arte com fundo transparente)."""
    from google import genai
    from google.genai import types

    if not chave:
        raise ValueError("Informe a chave da API do Gemini (aba Configurações).")
    desc_fundo, cor = FUNDOS[fundo]
    extra = f"\nAdditional instructions from the designer: {instrucao_extra}" if instrucao_extra.strip() else ""
    prompt = PROMPT.format(fundo=desc_fundo, extra=extra)

    client = genai.Client(api_key=chave)
    cfg_kwargs = {"response_modalities": ["IMAGE"]}
    if "pro" in modelo:
        cfg_kwargs["image_config"] = types.ImageConfig(image_size="4K")
    try:
        resp = client.models.generate_content(
            model=modelo, contents=[prompt, _preparar(img)],
            config=types.GenerateContentConfig(**cfg_kwargs))
    except Exception as e:
        if "image_config" not in cfg_kwargs:
            raise
        print("[aviso] saída 4K recusada, tentando resolução padrão:", e)
        cfg_kwargs.pop("image_config")
        resp = client.models.generate_content(
            model=modelo, contents=[prompt, _preparar(img)],
            config=types.GenerateContentConfig(**cfg_kwargs))

    chapada = None
    for cand in resp.candidates or []:
        for parte in (cand.content.parts if cand.content else []) or []:
            if parte.inline_data and parte.inline_data.data:
                chapada = Image.open(io.BytesIO(parte.inline_data.data)).convert("RGB")
                break
        if chapada:
            break
    if chapada is None:
        motivo = getattr(resp, "text", None) or str(getattr(resp, "prompt_feedback", "")) or "sem detalhes"
        raise RuntimeError(f"A IA não devolveu imagem ({motivo}). Tente outra foto ou o modelo Pro.")

    if not transparente:
        return chapada, chapada
    sem_fundo = remover_fundo_cor(chapada, cor=None, tolerancia=tolerancia, so_bordas=True)
    return chapada, aparar(sem_fundo, margem=4)


def _ordenar_cantos(p: np.ndarray) -> np.ndarray:
    s, d = p.sum(1), np.diff(p, axis=1).ravel()
    return np.array([p[s.argmin()], p[d.argmin()], p[s.argmax()], p[d.argmax()]], np.float32)


def endireitar(img: Image.Image, pontos: list[tuple[float, float]]) -> Image.Image:
    """Corrige perspectiva a partir de 4 cantos marcados (qualquer ordem)."""
    if len(pontos) != 4:
        raise ValueError("Marque exatamente 4 cantos da estampa.")
    src = _ordenar_cantos(np.array(pontos, np.float32))
    tl, tr, br, bl = src
    w = int(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl)))
    h = int(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr)))
    dst = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], np.float32)
    M = cv2.getPerspectiveTransform(src, dst)
    arr = np.asarray(img.convert("RGBA"))
    out = cv2.warpPerspective(arr, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return Image.fromarray(out, "RGBA")


def mascara_tecido(img: Image.Image, passo: int = 4) -> np.ndarray:
    """Acha o tecido em volta da estampa: região ligada às bordas que muda de
    cor só aos poucos (sombras/dobras), parando nas bordas nítidas da arte."""
    rgb = np.ascontiguousarray(np.asarray(img.convert("RGB")))
    suave = cv2.bilateralFilter(rgb, 7, 30, 7)
    h, w = rgb.shape[:2]
    mask = np.zeros((h + 2, w + 2), np.uint8)
    flags = 8 | cv2.FLOODFILL_MASK_ONLY | (255 << 8)
    tol = (passo,) * 3
    ref = np.median(np.concatenate([suave[0], suave[-1], suave[:, 0], suave[:, -1]]), axis=0)
    sementes = [(x, 0) for x in range(0, w, 8)] + [(x, h - 1) for x in range(0, w, 8)] + \
               [(0, y) for y in range(0, h, 8)] + [(w - 1, y) for y in range(0, h, 8)]
    for x, y in sementes:
        if mask[y + 1, x + 1] == 0 and np.abs(suave[y, x].astype(int) - ref).sum() < 90:
            cv2.floodFill(suave, mask, (x, y), 0, tol, tol, flags)
    return mask[1:-1, 1:-1] > 0


def achatar_iluminacao(img: Image.Image, forca: float = 1.0) -> Image.Image:
    """Remove sombras de dobras usando o tecido como referência de luz."""
    rgba = img.convert("RGBA")
    a = np.asarray(rgba).astype(np.float32)
    tecido = mascara_tecido(rgba).astype(np.float32)
    if tecido.mean() < 0.05:  # quase sem tecido visível: não dá para medir a luz
        return rgba
    L = cv2.cvtColor(a[..., :3].astype(np.uint8), cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32)
    padrao = np.percentile(L[tecido > 0], 90)

    def estimar(sigma):
        num = cv2.GaussianBlur(L * tecido, (0, 0), sigma)
        den = cv2.GaussianBlur(tecido, (0, 0), sigma)
        return np.where(den > 1e-4, num / np.maximum(den, 1e-4), padrao), den

    # Fina perto do tecido (pega a dobra com precisão), larga no miolo da arte.
    fina, den_f = estimar(max(img.size) / 50)
    media, den_m = estimar(max(img.size) / 15)
    larga, _ = estimar(max(img.size) / 4)
    media = np.where(den_m > 0.02, media, larga)
    peso = np.clip(den_f / 0.35, 0, 1)
    luz = peso * fina + (1 - peso) * media
    ref = np.percentile(luz[tecido > 0], 95)
    ganho = np.clip(ref / np.maximum(luz, 1), 1.0, 2.5) ** forca
    rgb = np.clip(a[..., :3] * ganho[..., None], 0, 255)
    return Image.fromarray(np.dstack([rgb, a[..., 3]]).astype(np.uint8), "RGBA")
