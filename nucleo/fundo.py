"""Remoção de fundo.

Dois modos:
- "ia": rede neural (rembg). Serve para fotos e fundos complexos.
- "cor": remove um fundo de cor lisa (ex.: branco) que esteja ligado às bordas.
  Preserva os brancos DENTRO da arte (olhos, letras vazadas), que a IA
  costuma apagar, e limpa o halo de cor nas bordas.
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

MODELOS_IA = {
    "Rápido (isnet)": "isnet-general-use",
    "Máxima qualidade (birefnet)": "birefnet-general",
    "Ilustração/anime": "isnet-anime",
}

_sessoes: dict[str, object] = {}


def _sessao(modelo: str):
    from rembg import new_session

    if modelo not in _sessoes:
        _sessoes[modelo] = new_session(modelo)
    return _sessoes[modelo]


def para_rgba(img: Image.Image) -> Image.Image:
    return img if img.mode == "RGBA" else img.convert("RGBA")


def cor_do_fundo(img: Image.Image) -> tuple[int, int, int]:
    """Estima a cor do fundo pela mediana dos pixels da borda."""
    a = np.asarray(img.convert("RGB"))
    borda = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    return tuple(int(v) for v in np.median(borda, axis=0))


def remover_fundo_ia(img: Image.Image, modelo: str = "isnet-general-use",
                     refinar_bordas: bool = True) -> Image.Image:
    from rembg import remove

    out = remove(
        img.convert("RGB"),
        session=_sessao(modelo),
        alpha_matting=refinar_bordas,
        alpha_matting_foreground_threshold=240,
        alpha_matting_background_threshold=10,
        alpha_matting_erode_size=8,
        post_process_mask=True,
    )
    return para_rgba(out)


def remover_fundo_cor(img: Image.Image, cor: tuple[int, int, int] | None = None,
                      tolerancia: int = 40, so_bordas: bool = True,
                      limpar_halo: bool = True) -> Image.Image:
    """Remove um fundo de cor sólida.

    tolerancia: 0-255, distância de cor considerada "fundo".
    so_bordas: apaga só o fundo ligado às bordas da imagem (mantém áreas
               da mesma cor dentro do desenho).
    """
    rgba = para_rgba(img)
    a = np.asarray(rgba).astype(np.float32)
    rgb, alpha_orig = a[..., :3], a[..., 3] / 255.0
    if cor is None:
        cor = cor_do_fundo(rgba)
    fundo = np.array(cor, dtype=np.float32)

    dist = np.linalg.norm(rgb - fundo, axis=2)
    tol = max(float(tolerancia), 1.0)
    lo, hi = tol * 0.5, tol * 1.5

    # Transição suave: dist <= lo => fundo, dist >= hi => arte.
    t = np.clip((dist - lo) / (hi - lo), 0, 1)
    alpha = t * t * (3 - 2 * t)

    if so_bordas:
        candidato = (dist < hi).astype(np.uint8)
        n, rot = cv2.connectedComponents(candidato, connectivity=8)
        bordas = np.unique(np.concatenate([rot[0], rot[-1], rot[:, 0], rot[:, -1]]))
        ligado = np.isin(rot, bordas[bordas != 0])
        alpha = np.where(ligado, alpha, 1.0)

    if limpar_halo:
        # "Des-mistura" a cor do fundo nas bordas semitransparentes.
        m = (alpha > 0.02) & (alpha < 0.98)
        aa = alpha[m][:, None]
        rgb[m] = np.clip((rgb[m] - (1 - aa) * fundo) / aa, 0, 255)

    alpha = alpha * alpha_orig
    out = np.dstack([rgb, alpha * 255]).round().astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def aparar(img: Image.Image, margem: int = 0) -> Image.Image:
    """Corta as sobras transparentes em volta da arte."""
    rgba = para_rgba(img)
    alpha = np.asarray(rgba)[..., 3]
    ys, xs = np.where(alpha > 8)
    if len(xs) == 0:
        return rgba
    x0, x1 = max(xs.min() - margem, 0), min(xs.max() + 1 + margem, rgba.width)
    y0, y1 = max(ys.min() - margem, 0), min(ys.max() + 1 + margem, rgba.height)
    return rgba.crop((x0, y0, x1, y1))
