# Conversor de Imagens

Programa simples pra Windows que converte imagens entre vários formatos, com uma interface escura e fácil de usar. Feito em Python (Tkinter + Pillow).

![Tela do Conversor de Imagens](docs/tela.png)

## O que faz

- **Entra:** JFIF, JPEG, JPG, PNG, WEBP, BMP, GIF, TIFF e ICO
- **Sai:** PNG, JPG, WEBP, BMP, GIF, TIFF, ICO ou **PDF** (um PDF por imagem ou todas juntas num só)
- Adiciona imagens por botão, por pasta inteira ou arrastando (arrastar precisa do `tkinterdnd2`, veja abaixo)
- Controle de qualidade pra JPG e WEBP
- Transparência vira fundo branco ao converter pra JPG e PDF
- Corrige a rotação de fotos de celular
- **Nunca sobrescreve nem altera os originais**: se o nome já existir, cria `nome (1).png`
- **Cancelar** no meio da conversão e **Desfazer** (manda os arquivos criados pra Lixeira)
- Lembra o formato, a qualidade e a pasta que você escolheu

## Baixar e usar (sem instalar nada)

Baixe o `ConversorDeImagens.exe` na aba [**Releases**](../../releases/latest) e dê dois cliques. Não precisa de Python.

> O Windows ou o antivírus pode avisar sobre o `.exe`, porque programas feitos com PyInstaller são marcados como suspeitos às vezes (falso positivo comum). Se preferir, rode pelo código, como abaixo.

## Rodar pelo código

Precisa de Python 3.10+ e do Pillow:

```bash
pip install pillow
python conversor.py
```

No Windows também dá pra dar dois cliques em `Abrir Conversor.bat`.

Arrastar e soltar é opcional:

```bash
pip install tkinterdnd2
```

## Gerar o .exe você mesmo

```bash
pip install pyinstaller pillow
pyinstaller --onefile --windowed --name ConversorDeImagens --icon icone.ico conversor.py
```

O arquivo sai em `dist/ConversorDeImagens.exe`. Tem também o `Compilar EXE.bat` que faz isso.

## IHC (Interação Humano-Computador)

O app foi feito aplicando as 10 heurísticas de Nielsen, a lei de Fitts, a lei de Hick, Gestalt e acessibilidade (contraste WCAG AA, teclado). A lista do que foi aplicado, onde está no app e o que foi (e não foi) testado está em [README_IHC.md](README_IHC.md).

## Atalhos

| Atalho | O que faz |
|---|---|
| `Ctrl+O` | Adicionar imagens |
| `Ctrl+Shift+O` | Adicionar pasta |
| `Ctrl+A` | Selecionar tudo na lista |
| `Delete` | Tirar da lista (não apaga o arquivo) |
| `Ctrl+Enter` | Converter |
| `Esc` | Cancelar a conversão |
| `F1` | Ajuda |

## Licença

[MIT](LICENSE): pode usar, copiar, modificar e distribuir, mantendo o aviso de copyright.

---

Feito por Diego · [github.com/Diego-sfrr](https://github.com/Diego-sfrr)
