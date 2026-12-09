"""Extrator de Estampas: interface no navegador, rodando no seu computador.

Inicie com:  python app.py   (ou dê dois cliques em iniciar.bat no Windows)
"""
from __future__ import annotations

import time
import traceback
import zipfile
from pathlib import Path

import gradio as gr
from PIL import Image, ImageDraw

from nucleo import extrair, fundo, resolucao, separar

RAIZ = Path(__file__).resolve().parent
SAIDAS = RAIZ / "saidas"


# ---------------------------------------------------------------- utilidades
def pasta_saida() -> Path:
    p = SAIDAS / time.strftime("%Y-%m-%d")
    p.mkdir(parents=True, exist_ok=True)
    return p


def salvar(img: Image.Image, nome: str, dpi: int = 300) -> str:
    caminho = pasta_saida() / f"{time.strftime('%H%M%S')}_{nome}.png"
    img.save(caminho, dpi=img.info.get("dpi", (dpi, dpi)), optimize=False)
    return str(caminho)


def zipar(caminhos: list[str], nome: str) -> str:
    destino = pasta_saida() / f"{time.strftime('%H%M%S')}_{nome}.zip"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for c in caminhos:
            z.write(c, Path(c).name)
    return str(destino)


def erro(e: Exception):
    traceback.print_exc()
    raise gr.Error(str(e))


def abrir(arq) -> Image.Image:
    img = Image.open(arq if isinstance(arq, str) else arq.name)
    img.load()
    return img


# ---------------------------------------------------------------- 1. extrair
def ex_ia(img, modelo, cor_fundo, extra, transparente, tolerancia):
    if img is None:
        raise gr.Error("Envie uma foto.")
    try:
        chapada, final = extrair.extrair_com_ia(
            img, extrair.carregar_chave(), modelo, cor_fundo, extra, transparente, int(tolerancia))
    except Exception as e:
        erro(e)
    return final, salvar(final, "estampa"), salvar(chapada, "estampa_fundo_liso")


def ex_mostrar(img):
    return img, [], "Clique nos 4 cantos da estampa (0/4)."


def ex_marcar(original, pontos, evt: gr.SelectData):
    if original is None:
        return gr.update(), pontos, "Envie uma foto primeiro."
    pontos = (pontos + [tuple(evt.index)])[-4:]
    vis = original.convert("RGB").copy()
    d = ImageDraw.Draw(vis)
    r = max(vis.size) // 120 + 3
    if len(pontos) > 1:
        d.line(pontos + ([pontos[0]] if len(pontos) == 4 else []), fill=(255, 0, 80), width=max(r // 2, 2))
    for x, y in pontos:
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 0, 80), outline="white", width=2)
    return vis, pontos, f"Cantos marcados: {len(pontos)}/4."


def ex_manual(original, pontos, achatar, modo_fundo, modelo_ia, furos=True):
    if original is None or len(pontos) != 4:
        raise gr.Error("Envie a foto e marque os 4 cantos da estampa.")
    try:
        img = extrair.endireitar(original, pontos)
        img = img.crop((2, 2, img.width - 2, img.height - 2))  # tira a borda da interpolação
        if achatar:
            img = extrair.achatar_iluminacao(img)
        if modo_fundo == "IA":
            img = fundo.remover_fundo_ia(img, fundo.MODELOS_IA[modelo_ia])
        elif modo_fundo == "Cor do tecido":
            img = fundo.remover_fundo_cor(img, tolerancia=45, so_bordas=not furos)
        img = fundo.aparar(img, 4)
    except Exception as e:
        erro(e)
    return img, salvar(img, "estampa_manual")


# ---------------------------------------------------------------- 2. fundo
def fu_remover(img, modo, modelo, refinar, tolerancia, so_bordas, halo, cortar):
    if img is None:
        raise gr.Error("Envie uma imagem.")
    try:
        if modo == "IA (fotos e fundos complexos)":
            out = fundo.remover_fundo_ia(img, fundo.MODELOS_IA[modelo], refinar)
        else:
            out = fundo.remover_fundo_cor(img, None, int(tolerancia), so_bordas, halo)
        if cortar:
            out = fundo.aparar(out, 4)
    except Exception as e:
        erro(e)
    return out, salvar(out, "sem_fundo")


# ---------------------------------------------------------------- 3. resolução
def re_ampliar(img, modelo, largura_cm, fator, dpi):
    if img is None:
        raise gr.Error("Envie uma imagem.")
    try:
        out, info = resolucao.para_impressao(
            img, float(largura_cm) or None, int(dpi), resolucao.MODELOS[modelo], int(fator))
    except Exception as e:
        erro(e)
    prev = out.copy()
    prev.thumbnail((1600, 1600))
    return prev, salvar(out, f"impressao_{int(dpi)}dpi"), info


# ---------------------------------------------------------------- 4. separar
def se_separar(img, distancia, area_min):
    if img is None:
        raise gr.Error("Envie uma imagem.")
    try:
        pecas = separar.separar_elementos(img, int(distancia), float(area_min))
    except Exception as e:
        erro(e)
    if not pecas:
        raise gr.Error("Nenhum elemento encontrado. Diminua a área mínima.")
    caminhos = [salvar(p, f"elemento_{i + 1:02d}") for i, p in enumerate(pecas)]
    return caminhos, zipar(caminhos, "elementos"), f"{len(pecas)} elemento(s) separados."


# ---------------------------------------------------------------- 5. lote
def lote(arquivos, usar_ia, modelo_ia, cor_fundo, modo_fundo, largura_cm, dpi, modelo_res, fazer_sep,
         progresso=gr.Progress()):
    if not arquivos:
        raise gr.Error("Envie uma ou mais imagens.")
    chave = extrair.carregar_chave()
    gerados, log = [], []
    for arq in progresso.tqdm(arquivos, desc="Processando"):
        nome = Path(arq if isinstance(arq, str) else arq.name).stem
        try:
            img = abrir(arq)
            if usar_ia:
                _, img = extrair.extrair_com_ia(img, chave, modelo_ia, cor_fundo)
            elif modo_fundo == "IA":
                img = fundo.aparar(fundo.remover_fundo_ia(img), 4)
            elif modo_fundo == "Cor lisa":
                img = fundo.aparar(fundo.remover_fundo_cor(img), 4)
            if float(largura_cm) > 0:
                img, _ = resolucao.para_impressao(img, float(largura_cm), int(dpi), resolucao.MODELOS[modelo_res])
            gerados.append(salvar(img, nome))
            if fazer_sep:
                for i, p in enumerate(separar.separar_elementos(img)):
                    gerados.append(salvar(p, f"{nome}_elemento_{i + 1:02d}"))
            log.append(f"OK  {nome}")
        except Exception as e:
            traceback.print_exc()
            log.append(f"ERRO {nome}: {e}")
    z = zipar(gerados, "lote") if gerados else None
    return z, "\n".join(log) + f"\n\nArquivos também salvos em: {pasta_saida()}"


# ---------------------------------------------------------------- config
def cfg_salvar(chave):
    extrair.salvar_chave(chave)
    return "Chave salva neste computador (config.json)."


def status():
    exe = resolucao.executavel_esrgan()
    esr = f"Real-ESRGAN: OK ({exe})" if exe else \
        "Real-ESRGAN: NÃO encontrado (rode o instalador). Usando ampliação clássica."
    ch = "Chave do Gemini: configurada" if extrair.carregar_chave() else \
        "Chave do Gemini: NÃO configurada (necessária só para 'Extrair com IA')"
    return f"{esr}\n{ch}\nSaídas em: {SAIDAS}"


# ---------------------------------------------------------------- interface
IMG = dict(type="pil", image_mode="RGBA", format="png")

with gr.Blocks(title="Extrator de Estampas") as demo:
    gr.Markdown("# Extrator de Estampas\nTira a arte da foto, remove o fundo, prepara para impressão "
                "e separa elementos. Tudo é salvo também na pasta `saidas`.")

    with gr.Tab("1. Extrair da foto"):
        with gr.Tab("Com IA (recomendado)"):
            gr.Markdown("Envie a foto da camiseta, mockup ou print. A IA tira dobras, sombra, tecido "
                        "e perspectiva e devolve a arte chapada.")
            with gr.Row():
                with gr.Column():
                    e_in = gr.Image(label="Foto", **IMG)
                    e_mod = gr.Dropdown(extrair.MODELOS_GEMINI, value=extrair.MODELOS_GEMINI[0],
                                        allow_custom_value=True, label="Modelo",
                                        info="Flash = rápido e barato. Pro = mais fiel em artes difíceis, saída 4K.")
                    e_cor = gr.Dropdown(list(extrair.FUNDOS), value=list(extrair.FUNDOS)[0],
                                        label="Fundo temporário",
                                        info="Use uma cor que NÃO exista na arte. Ele é removido depois.")
                    e_extra = gr.Textbox(label="Instruções extras (opcional)",
                                         placeholder="ex.: ignore a etiqueta da gola; mantenha o texto em vermelho")
                    with gr.Row():
                        e_transp = gr.Checkbox(True, label="Fundo transparente")
                        e_tol = gr.Slider(10, 150, 60, step=5, label="Tolerância do fundo")
                    e_btn = gr.Button("Extrair estampa", variant="primary")
                with gr.Column():
                    e_out = gr.Image(label="Resultado", **IMG)
                    e_arq = gr.File(label="PNG transparente")
                    e_arq2 = gr.File(label="PNG com fundo liso")
            e_btn.click(ex_ia, [e_in, e_mod, e_cor, e_extra, e_transp, e_tol], [e_out, e_arq, e_arq2])

        with gr.Tab("Manual (sem internet)"):
            gr.Markdown("Envie a foto e **clique nos 4 cantos** da estampa na imagem da direita. "
                        "O programa endireita a perspectiva e tira o fundo.")
            m_pts = gr.State([])
            m_orig = gr.State(None)
            with gr.Row():
                with gr.Column():
                    m_in = gr.Image(label="Foto", **IMG)
                    m_ach = gr.Checkbox(False, label="Suavizar sombras das dobras (use só em fotos com sombra forte)")
                    m_fundo = gr.Radio(["IA", "Cor do tecido", "Manter"], value="Cor do tecido",
                                       label="Remover fundo (tecido)")
                    m_furos = gr.Checkbox(True, label="Remover também o tecido que aparece dentro da arte (furos, letras vazadas)")
                    m_mod = gr.Dropdown(list(fundo.MODELOS_IA), value=list(fundo.MODELOS_IA)[0], label="Modelo IA")
                    with gr.Row():
                        m_limpar = gr.Button("Limpar cantos")
                        m_btn = gr.Button("Extrair", variant="primary")
                with gr.Column():
                    m_vis = gr.Image(label="Clique nos 4 cantos aqui", type="pil", interactive=False)
                    m_msg = gr.Markdown()
                    m_out = gr.Image(label="Resultado", **IMG)
                    m_arq = gr.File(label="PNG")
            m_in.change(lambda i: i, m_in, m_orig).then(ex_mostrar, m_in, [m_vis, m_pts, m_msg])
            m_vis.select(ex_marcar, [m_orig, m_pts], [m_vis, m_pts, m_msg])
            m_limpar.click(ex_mostrar, m_orig, [m_vis, m_pts, m_msg])
            m_btn.click(ex_manual, [m_orig, m_pts, m_ach, m_fundo, m_mod, m_furos], [m_out, m_arq])

    with gr.Tab("2. Remover fundo"):
        with gr.Row():
            with gr.Column():
                f_in = gr.Image(label="Imagem", **IMG)
                f_modo = gr.Radio(["Cor lisa (arte em fundo branco/preto/etc.)", "IA (fotos e fundos complexos)"],
                                  value="Cor lisa (arte em fundo branco/preto/etc.)", label="Modo")
                with gr.Accordion("Opções do modo Cor lisa", open=True):
                    f_tol = gr.Slider(5, 150, 40, step=1, label="Tolerância")
                    f_bord = gr.Checkbox(True, label="Apagar só o fundo ligado às bordas (mantém brancos internos)")
                    f_halo = gr.Checkbox(True, label="Limpar halo/serrilhado de cor nas bordas")
                with gr.Accordion("Opções do modo IA", open=False):
                    f_mod = gr.Dropdown(list(fundo.MODELOS_IA), value=list(fundo.MODELOS_IA)[0], label="Modelo")
                    f_ref = gr.Checkbox(True, label="Refinar bordas (cabelo, pelos, bordas finas)")
                f_cut = gr.Checkbox(True, label="Cortar sobras transparentes")
                f_btn = gr.Button("Remover fundo", variant="primary")
            with gr.Column():
                f_out = gr.Image(label="Resultado", **IMG)
                f_arq = gr.File(label="PNG")
        f_btn.click(fu_remover, [f_in, f_modo, f_mod, f_ref, f_tol, f_bord, f_halo, f_cut], [f_out, f_arq])

    with gr.Tab("3. Aumentar resolução"):
        with gr.Row():
            with gr.Column():
                r_in = gr.Image(label="Imagem", **IMG)
                r_mod = gr.Dropdown(list(resolucao.MODELOS), value=list(resolucao.MODELOS)[0], label="Tipo de imagem")
                r_cm = gr.Number(30, label="Largura final da estampa (cm). 0 = usar o fator abaixo",
                                 info="Ex.: A4 ≈ 21 cm, A3 ≈ 29,7 cm, peito/bolso ≈ 10 cm")
                r_fat = gr.Radio([2, 4, 8], value=4, label="Fator (se largura = 0)")
                r_dpi = gr.Radio([150, 200, 300], value=300, label="DPI")
                r_btn = gr.Button("Aumentar resolução", variant="primary")
            with gr.Column():
                r_out = gr.Image(label="Prévia", **IMG)
                r_info = gr.Textbox(label="Tamanho final")
                r_arq = gr.File(label="PNG em alta (arquivo completo)")
        r_btn.click(re_ampliar, [r_in, r_mod, r_cm, r_fat, r_dpi], [r_out, r_arq, r_info])

    with gr.Tab("4. Separar elementos"):
        with gr.Row():
            with gr.Column():
                s_in = gr.Image(label="Arte (com fundo transparente ou liso)", **IMG)
                s_dist = gr.Slider(1, 100, 15, step=1, label="Distância para juntar (px)",
                                   info="Aumente para manter letras de uma palavra juntas.")
                s_area = gr.Slider(0.01, 5, 0.2, step=0.01, label="Ignorar pedaços menores que (% da imagem)")
                s_btn = gr.Button("Separar", variant="primary")
            with gr.Column():
                s_gal = gr.Gallery(label="Elementos", columns=4, format="png")
                s_msg = gr.Markdown()
                s_zip = gr.File(label="Todos (ZIP)")
        s_btn.click(se_separar, [s_in, s_dist, s_area], [s_gal, s_zip, s_msg])

    with gr.Tab("5. Lote (várias imagens)"):
        with gr.Row():
            with gr.Column():
                l_in = gr.File(file_count="multiple", file_types=["image"], label="Imagens")
                l_ia = gr.Checkbox(False, label="Extrair da foto com IA (Gemini)")
                l_mod = gr.Dropdown(extrair.MODELOS_GEMINI, value=extrair.MODELOS_GEMINI[0],
                                    allow_custom_value=True, label="Modelo Gemini")
                l_cor = gr.Dropdown(list(extrair.FUNDOS), value=list(extrair.FUNDOS)[0], label="Fundo temporário")
                l_fundo = gr.Radio(["Cor lisa", "IA", "Manter"], value="Cor lisa",
                                   label="Remover fundo (se não usar a IA acima)")
                l_cm = gr.Number(30, label="Largura de impressão (cm). 0 = não ampliar")
                l_dpi = gr.Radio([150, 200, 300], value=300, label="DPI")
                l_res = gr.Dropdown(list(resolucao.MODELOS), value=list(resolucao.MODELOS)[0], label="Tipo de imagem")
                l_sep = gr.Checkbox(False, label="Também separar elementos")
                l_btn = gr.Button("Processar tudo", variant="primary")
            with gr.Column():
                l_zip = gr.File(label="Resultado (ZIP)")
                l_log = gr.Textbox(label="Relatório", lines=12)
        l_btn.click(lote, [l_in, l_ia, l_mod, l_cor, l_fundo, l_cm, l_dpi, l_res, l_sep], [l_zip, l_log])

    with gr.Tab("Configurações"):
        c_chave = gr.Textbox(label="Chave da API do Google Gemini", type="password",
                             value=extrair.carregar_chave(),
                             info="Crie em aistudio.google.com > Get API key. Fica salva só neste computador.")
        c_btn = gr.Button("Salvar chave")
        c_msg = gr.Markdown()
        c_status = gr.Textbox(label="Status", lines=3)
        c_btn.click(cfg_salvar, c_chave, c_msg).then(status, None, c_status)
        demo.load(status, None, c_status)


if __name__ == "__main__":
    SAIDAS.mkdir(exist_ok=True)
    demo.queue().launch(inbrowser=True, server_name="127.0.0.1")
