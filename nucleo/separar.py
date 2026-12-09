"""Separa os elementos de uma arte (desenhos, textos, ícones) em PNGs individuais."""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

from .fundo import para_rgba, remover_fundo_cor


def separar_elementos(img: Image.Image, distancia_juntar: int = 15, area_min_pct: float = 0.2,
                      margem: int = 10) -> list[Image.Image]:
    """Retorna cada elemento como um PNG recortado com fundo transparente.

    distancia_juntar: em px. Partes mais próximas que isso viram um elemento só
                      (ex.: letras de uma mesma palavra). Aumente para agrupar mais.
    area_min_pct: ignora sujeiras menores que essa % da área da imagem.
    """
    rgba = para_rgba(img)
    a = np.asarray(rgba)
    if a[..., 3].min() == 255:  # sem transparência: remove fundo liso antes
        rgba = remover_fundo_cor(rgba)
        a = np.asarray(rgba)

    mascara = (a[..., 3] > 20).astype(np.uint8)
    k = max(int(distancia_juntar), 1)
    nucleo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1))
    agrupada = cv2.dilate(mascara, nucleo)

    n, rot, stats, _ = cv2.connectedComponentsWithStats(agrupada, connectivity=8)
    area_min = a.shape[0] * a.shape[1] * area_min_pct / 100
    pecas = []
    for i in range(1, n):
        reg = rot == i
        if (reg & (mascara > 0)).sum() < area_min:
            continue
        x, y, w, h = stats[i, :4]
        x0, y0 = max(x - margem, 0), max(y - margem, 0)
        x1, y1 = min(x + w + margem, a.shape[1]), min(y + h + margem, a.shape[0])
        recorte = a[y0:y1, x0:x1].copy()
        recorte[..., 3] = np.where(reg[y0:y1, x0:x1], recorte[..., 3], 0)
        pecas.append((y, x, Image.fromarray(recorte, "RGBA")))

    pecas.sort(key=lambda p: (p[0] // 50, p[1]))  # ordem de leitura
    return [p[2] for p in pecas]
