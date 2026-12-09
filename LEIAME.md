# Extrator de Estampas

Programa para o computador que prepara artes de camiseta para impressão:

| Função | O que faz |
|---|---|
| **1. Extrair da foto** | Tira a estampa de uma foto de camiseta, mockup ou print. **Com IA**: o Gemini tira dobras, sombras, textura do tecido e perspectiva e devolve a arte chapada. **Manual (sem internet)**: você clica nos 4 cantos da estampa, o programa endireita, corrige a sombra das dobras e tira o tecido. |
| **2. Remover fundo** | **Cor lisa**: tira fundo branco, preto etc. **sem apagar os brancos de dentro da arte** (olhos, letras vazadas) e limpa o halo/serrilhado nas bordas. **IA**: para fotos e fundos complexos (3 modelos, inclusive um para ilustração). |
| **3. Aumentar resolução** | Amplia com IA (Real-ESRGAN) até o **tamanho de impressão em cm a 300 DPI**, mantendo a transparência. O PNG já sai com o DPI gravado. |
| **4. Separar elementos** | Corta cada desenho, texto ou ícone da arte em PNGs separados (e um ZIP com todos). |
| **5. Lote** | Faz tudo isso com várias imagens de uma vez. |

Tudo o que você gera também fica salvo na pasta `saidas/<data>`.

## Instalação no Windows (uma vez só)

1. Instale o **Python 3.11 ou 3.12** em <https://www.python.org/downloads/>.
   Na primeira tela do instalador, marque **"Add python.exe to PATH"**.
2. Baixe esta pasta (no GitHub: botão verde **Code > Download ZIP**) e descompacte.
3. Dê dois cliques em **`instalar.bat`**. Leva alguns minutos: baixa as bibliotecas,
   o Real-ESRGAN e o modelo de remoção de fundo.

No Mac/Linux: `./instalar.sh` e depois `./iniciar.sh`.

## Uso

Dê dois cliques em **`iniciar.bat`**. O programa abre no navegador
(endereço `127.0.0.1:7860`), mas **roda inteiro no seu computador**: suas
imagens não vão para a internet, exceto quando você usa "Extrair com IA".
Para fechar, feche a janela preta.

### Chave do Gemini (só para "Extrair com IA")

1. Entre em <https://aistudio.google.com>, clique em **Get API key** e crie uma chave.
2. No programa, aba **Configurações**, cole a chave e clique em **Salvar chave**.
   Ela fica guardada só neste computador, no arquivo `config.json`.

O Google cobra por imagem gerada (veja os preços na página do Google AI Studio).
Modelos:
- `gemini-2.5-flash-image`: rápido e barato, bom para a maioria das fotos.
- `gemini-3-pro-image-preview`: mais fiel em artes difíceis (muito texto, detalhes finos), saída em 4K.

Se o Google lançar um modelo novo, é só digitar o nome no campo **Modelo**.

## Dicas

- **Fluxo completo de uma foto:** aba 1 (Com IA) → baixe o PNG transparente → aba 3 com a
  largura da estampa em cm → aba 4 se quiser os elementos separados.
- **Fundo temporário da IA:** escolha uma cor que **não existe** na arte. Arte com verde → use Magenta.
- **Sobrou contorno do fundo?** Aumente a *Tolerância*. **Comeu parte da arte?** Diminua.
- **Letras de uma palavra saíram separadas?** Na aba 4, aumente a *Distância para juntar*.
- **Tamanhos comuns:** peito/bolso ≈ 10 cm · A4 ≈ 21 cm · A3 ≈ 29,7 cm (300 DPI).
- O aumento de resolução usa a placa de vídeo (NVIDIA, AMD ou Intel). Sem placa compatível,
  o programa usa um método clássico automaticamente (a aba Configurações mostra o status).

## Linha de comando (pastas inteiras)

```bat
.venv\Scripts\activate
python lote.py C:\minhas_artes --fundo cor --largura-cm 30
python lote.py C:\fotos --ia --modelo gemini-3-pro-image-preview --largura-cm 28 --separar
```

Use `python lote.py --help` para ver todas as opções.
