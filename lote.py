"""Processa uma pasta inteira sem abrir a interface.

Exemplos:
  python lote.py entrada/ --fundo cor --largura-cm 30
  python lote.py fotos/ --ia --modelo gemini-3-pro-image-preview --largura-cm 28 --separar
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

from nucleo import extrair, fundo, resolucao, separar

EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def main():
    ap = argparse.ArgumentParser(description="Extrator de Estampas em lote")
    ap.add_argument("entrada", type=Path, help="pasta com imagens (ou um arquivo)")
    ap.add_argument("-o", "--saida", type=Path, default=Path("saidas/lote"))
    ap.add_argument("--ia", action="store_true", help="extrair a estampa da foto com o Gemini")
    ap.add_argument("--modelo", default=extrair.MODELOS_GEMINI[0])
    ap.add_argument("--fundo", choices=["cor", "ia", "manter"], default="cor",
                    help="remoção de fundo quando não usar --ia")
    ap.add_argument("--largura-cm", type=float, default=0, help="largura de impressão; 0 = não ampliar")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--foto", action="store_true", help="usar modelo de ampliação para fotos realistas")
    ap.add_argument("--separar", action="store_true", help="também salvar cada elemento separado")
    a = ap.parse_args()

    arquivos = [a.entrada] if a.entrada.is_file() else \
        sorted(p for p in a.entrada.iterdir() if p.suffix.lower() in EXTS)
    a.saida.mkdir(parents=True, exist_ok=True)
    modelo_res = resolucao.MODELOS["Foto realista" if a.foto else "Arte / ilustração / estampa"]
    chave = extrair.carregar_chave()

    for i, arq in enumerate(arquivos, 1):
        print(f"[{i}/{len(arquivos)}] {arq.name} ...", end=" ", flush=True)
        try:
            img = Image.open(arq)
            img.load()
            if a.ia:
                _, img = extrair.extrair_com_ia(img, chave, a.modelo)
            elif a.fundo == "cor":
                img = fundo.aparar(fundo.remover_fundo_cor(img), 4)
            elif a.fundo == "ia":
                img = fundo.aparar(fundo.remover_fundo_ia(img), 4)
            info = ""
            if a.largura_cm > 0:
                img, info = resolucao.para_impressao(img, a.largura_cm, a.dpi, modelo_res)
            img.save(a.saida / f"{arq.stem}.png", dpi=(a.dpi, a.dpi))
            if a.separar:
                for j, p in enumerate(separar.separar_elementos(img), 1):
                    p.save(a.saida / f"{arq.stem}_elemento_{j:02d}.png", dpi=(a.dpi, a.dpi))
            print("ok", info)
        except Exception as e:
            print("ERRO:", e)
    print(f"\nPronto. Arquivos em: {a.saida.resolve()}")


if __name__ == "__main__":
    main()
