"""
Conversor de Imagens
--------------------
Converte JFIF, JPEG, JPG, PNG, WEBP, BMP, GIF, TIFF e ICO para
PNG, JPG, WEBP, BMP, GIF, TIFF, ICO ou PDF (um PDF por imagem ou todas juntas).

Precisa so de Python + Pillow (pip install pillow).
Arrastar e soltar e opcional: pip install tkinterdnd2

Principios de IHC aplicados (veja README_IHC.md): heuristicas de Nielsen,
lei de Fitts, lei de Hick, Gestalt, acessibilidade (contraste, teclado).
"""
import ctypes
import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from ctypes import wintypes
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps

try:  # arrastar e soltar (opcional)
    from tkinterdnd2 import DND_FILES, TkinterDnD

    HAS_DND = True
except Exception:  # noqa: BLE001
    HAS_DND = False

# ----------------------------------------------------------------------------
# Nucleo da conversao (sem interface, da pra testar separado)
# ----------------------------------------------------------------------------
IN_EXTS = {
    ".jfif", ".jpg", ".jpeg", ".jpe", ".jif", ".png", ".webp",
    ".bmp", ".gif", ".tif", ".tiff", ".ico", ".dib",
}

# nome na tela -> (extensao, formato do Pillow)
FORMATS = {
    "PNG": (".png", "PNG"),
    "JPG": (".jpg", "JPEG"),
    "WEBP": (".webp", "WEBP"),
    "BMP": (".bmp", "BMP"),
    "GIF": (".gif", "GIF"),
    "TIFF": (".tiff", "TIFF"),
    "ICO": (".ico", "ICO"),
    "PDF": (".pdf", "PDF"),
}
# Linguagem do usuario (nao do programador): o que cada formato significa.
FORMAT_HINTS = {
    "PNG": "Sem perda de qualidade e aceita fundo transparente.",
    "JPG": "Arquivo leve, ideal pra fotos. Nao guarda transparencia.",
    "WEBP": "Formato moderno e bem leve, otimo pra sites.",
    "BMP": "Sem compressao: os arquivos ficam grandes.",
    "GIF": "So 256 cores, bom pra imagens simples.",
    "TIFF": "Qualidade maxima, usado em impressao.",
    "ICO": "Icone do Windows (ate 256 x 256).",
    "PDF": "Documento pra enviar, imprimir ou guardar.",
}
SAME_EXTS = {
    "PNG": {".png"}, "JPG": {".jpg", ".jpeg", ".jpe", ".jif", ".jfif"},
    "WEBP": {".webp"}, "BMP": {".bmp", ".dib"}, "GIF": {".gif"},
    "TIFF": {".tif", ".tiff"}, "ICO": {".ico"}, "PDF": set(),
}
NO_ALPHA = {"JPEG", "BMP", "PDF"}  # formatos que nao guardam transparencia


def collect_images(paths):
    """Recebe arquivos e/ou pastas e devolve so as imagens suportadas."""
    found = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            for root, _dirs, files in os.walk(p):
                for f in sorted(files):
                    if Path(f).suffix.lower() in IN_EXTS:
                        found.append(str(Path(root) / f))
        elif p.is_file() and p.suffix.lower() in IN_EXTS:
            found.append(str(p))
    return found


def unique_path(path: Path) -> Path:
    """Nunca sobrescreve: se ja existir, vira 'nome (1).ext', 'nome (2).ext'..."""
    if not path.exists():
        return path
    n = 1
    while True:
        cand = path.with_name(f"{path.stem} ({n}){path.suffix}")
        if not cand.exists():
            return cand
        n += 1


def load_image(path, target_fmt):
    """Abre a imagem, corrige rotacao do celular e ajusta o modo de cor."""
    img = Image.open(path)
    img.seek(0)  # GIF/TIFF animado: pega o primeiro quadro
    img = ImageOps.exif_transpose(img)

    if target_fmt in NO_ALPHA:
        has_alpha = img.mode in ("RGBA", "LA", "PA") or (
            img.mode == "P" and "transparency" in img.info
        )
        if has_alpha:
            rgba = img.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[-1])
            return bg
        return img.convert("RGB")

    if img.mode not in ("RGB", "RGBA", "L", "LA", "P"):
        img = img.convert("RGBA" if "A" in img.mode else "RGB")
    return img


def convert_one(src, out_dir, fmt_name, quality=90):
    """Converte um arquivo. Devolve o caminho do arquivo criado."""
    ext, pil_fmt = FORMATS[fmt_name]
    img = load_image(src, pil_fmt)
    dest = unique_path(Path(out_dir) / (Path(src).stem + ext))

    kw = {}
    if pil_fmt in ("JPEG", "WEBP"):
        kw["quality"] = int(quality)
    if pil_fmt in ("JPEG", "PNG"):
        kw["optimize"] = True
    if pil_fmt == "PDF":
        kw["resolution"] = 100.0
    if pil_fmt == "ICO":
        img.thumbnail((256, 256))
        kw["sizes"] = [img.size]

    img.save(dest, pil_fmt, **kw)
    return str(dest)


def merge_pdf(srcs, out_dir):
    """Junta varias imagens num PDF so (uma pagina por imagem)."""
    pages = [load_image(s, "PDF") for s in srcs]
    base = Path(srcs[0]).stem + "_juntos" if len(srcs) > 1 else Path(srcs[0]).stem
    dest = unique_path(Path(out_dir) / (base + ".pdf"))
    pages[0].save(
        dest, "PDF", save_all=True, append_images=pages[1:], resolution=100.0
    )
    return str(dest)


def friendly_error(e):
    """Heuristica 9 de Nielsen: erro em linguagem simples, dizendo o que fazer."""
    msg = str(e)
    if isinstance(e, PermissionError):
        return "Sem permissao pra salvar nessa pasta. Escolha outra pasta."
    if isinstance(e, FileNotFoundError):
        return "Arquivo nao encontrado (foi movido ou apagado?)."
    if isinstance(e, Image.DecompressionBombError):
        return "Imagem grande demais pra abrir com seguranca."
    if "cannot identify image file" in msg or isinstance(e, Image.UnidentifiedImageError):
        return "Nao e uma imagem valida ou o arquivo esta corrompido."
    if "No space left" in msg or getattr(e, "errno", None) == 28:
        return "Sem espaco no disco. Libere espaco e tente de novo."
    if isinstance(e, OSError):
        return "O Windows nao deixou salvar o arquivo. Tente outra pasta."
    return "Nao deu pra converter esta imagem."


def human_size(n):
    if n < 1024 * 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n / 1024 / 1024:.1f} MB"


class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
        ("pFrom", ctypes.c_void_p), ("pTo", ctypes.c_void_p),
        ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.c_void_p),
    ]


def to_recycle_bin(paths):
    """Manda arquivos pra Lixeira (da pra restaurar). True se deu certo."""
    paths = [os.path.abspath(p) for p in paths if os.path.exists(p)]
    if not paths:
        return True
    buf = ctypes.create_unicode_buffer("\0".join(paths) + "\0\0")
    op = _SHFILEOPSTRUCTW()
    op.wFunc = 3  # FO_DELETE
    op.pFrom = ctypes.addressof(buf)
    # ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI
    op.fFlags = 0x40 | 0x10 | 0x4 | 0x400
    res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return res == 0 and not op.fAnyOperationsAborted


# ----------------------------------------------------------------------------
# Preferencias (Nielsen 7: eficiencia; lembra o que o usuario escolheu)
# ----------------------------------------------------------------------------
def config_path():
    env = os.environ.get("CONVERSOR_CONFIG")
    if env:
        return Path(env)
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / "ConversorDeImagens" / "config.json"


def load_config():
    try:
        return json.loads(config_path().read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def save_config(cfg):
    try:
        p = config_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


# ----------------------------------------------------------------------------
# Interface
# ----------------------------------------------------------------------------
# Paleta com contraste conferido (WCAG AA >= 4,5:1 para texto normal).
BG = "#12141a"
PANEL = "#1b1e27"
PANEL_2 = "#232734"
TEXT = "#e8e9ee"
MUTED = "#9aa0b4"
ACCENT = "#6a48f0"
ACCENT_HOVER = "#7a5af3"
GOOD = "#4ade80"
BAD = "#f87171"
WARN = "#fbbf24"

BaseTk = TkinterDnD.Tk if HAS_DND else tk.Tk

# Assinatura: e so trocar o texto aqui embaixo.
AUTHOR = "Diego"
SIGNATURE = f"Feito por {AUTHOR}  ·  2026"
SIGN_COLOR = "#b8a8ff"
GITHUB_USER = "Diego-sfrr"
GITHUB_URL = f"https://github.com/{GITHUB_USER}"

HELP_TEXT = """\
COMO USAR
  1. Adicione imagens (botao, arrastando, ou Ctrl+O).
  2. Escolha o formato de saida.
  3. Clique em Converter.

SEUS ARQUIVOS ORIGINAIS NUNCA SAO ALTERADOS
  O app sempre cria arquivos novos. Se o nome ja existir, ele cria
  "nome (1).png" em vez de sobrescrever.

ERROU? DESFAZ
  Depois de converter, o botao "Desfazer" manda os arquivos criados
  pra Lixeira. Voce pode restaurar de la.

ATALHOS
  Ctrl+O .............. adicionar imagens
  Ctrl+Shift+O ........ adicionar pasta
  Ctrl+A .............. selecionar tudo na lista
  Delete .............. tirar da lista
  Ctrl+Enter .......... converter
  Esc ................. cancelar a conversao
  F1 .................. esta ajuda
  Clique direito ...... menu do arquivo
  Duplo clique ........ erro: mostra o motivo / pronto: mostra o arquivo
"""


class Tooltip:
    """Dica ao passar o mouse (Nielsen 6: reconhecer em vez de lembrar)."""

    def __init__(self, widget, text, delay=600):
        self.w, self.text, self.delay = widget, text, delay
        self.tip = None
        self.job = None
        widget.bind("<Enter>", self._enter, add="+")
        widget.bind("<Leave>", self._leave, add="+")
        widget.bind("<ButtonPress>", self._leave, add="+")

    def _enter(self, _e):
        self._leave(None)
        self.job = self.w.after(self.delay, self._show)

    def _leave(self, _e):
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None
        if self.tip:
            self.tip.destroy()
            self.tip = None

    def _show(self):
        self.tip = tk.Toplevel(self.w)
        self.tip.overrideredirect(True)
        self.tip.attributes("-topmost", True)
        tk.Label(
            self.tip, text=self.text, bg=PANEL_2, fg=TEXT, padx=10, pady=6,
            font=("Segoe UI", 9), bd=1, relief="solid", justify="left",
        ).pack()
        x = self.w.winfo_rootx() + 8
        y = self.w.winfo_rooty() + self.w.winfo_height() + 6
        self.tip.geometry(f"+{x}+{y}")


class App(BaseTk):
    def __init__(self):
        super().__init__()
        self.base_title = "Conversor de Imagens"
        self.title(self.base_title)
        self.configure(bg=BG)
        self.geometry("1000x760")
        self.minsize(920, 680)

        cfg = load_config()
        self.files = []  # caminhos na ordem da lista
        self.done = {}  # origem -> (formato, destino) ja convertidos
        self.merged = None  # frozenset das origens ja juntadas em PDF
        self.errors = {}  # origem -> detalhe tecnico (pro duplo clique)
        self.run_outputs = {}  # origem -> destino da ultima rodada
        self.run_extra = []  # arquivos extras da ultima rodada (PDF junto)
        self.run_rows = []  # linhas que entraram no PDF junto
        self.last_dir = None
        self.q = queue.Queue()
        self.cancel_ev = threading.Event()
        self.busy = False

        fmt = cfg.get("fmt", "PNG")
        self.fmt_var = tk.StringVar(value=fmt if fmt in FORMATS else "PNG")
        self.quality_var = tk.IntVar(value=int(cfg.get("quality", 90)))
        self.merge_var = tk.BooleanVar(value=False)
        self.open_var = tk.BooleanVar(value=bool(cfg.get("open_after", True)))
        self.dest_mode = tk.StringVar(
            value=cfg.get("dest_mode", "same") if cfg.get("dest_mode") in ("same", "custom") else "same"
        )
        self.dest_dir = tk.StringVar(value=cfg.get("dest_dir", ""))
        self.status_var = tk.StringVar(value="Pronto pra comecar.")
        self.count_var = tk.StringVar(value="")
        self.summary_var = tk.StringVar(value="")

        self._style()
        self._build()
        self._bind_keys()
        self._on_change()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._poll)
        self._center()

    # ---------------------------------------------------------------- visual
    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        s.configure(
            "Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT,
            borderwidth=0, rowheight=32, font=("Segoe UI", 10),
        )
        s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.configure(
            "Treeview.Heading", background=PANEL_2, foreground=MUTED,
            borderwidth=0, font=("Segoe UI", 9, "bold"), padding=(8, 7),
        )
        s.map("Treeview.Heading", background=[("active", PANEL_2)])
        s.map(
            "Treeview",
            background=[("selected", ACCENT)],
            foreground=[("selected", "#ffffff")],
        )
        s.configure(
            "TCombobox", fieldbackground=PANEL_2, background=PANEL_2,
            foreground=TEXT, arrowcolor=TEXT, borderwidth=0, padding=6,
            selectbackground=PANEL_2, selectforeground=TEXT,
            bordercolor=PANEL_2, lightcolor=PANEL_2, darkcolor=PANEL_2,
        )
        s.map(
            "TCombobox",
            fieldbackground=[("readonly", PANEL_2)],
            foreground=[("readonly", TEXT)],
            bordercolor=[("focus", ACCENT)],
        )
        self.option_add("*TCombobox*Listbox.background", PANEL_2)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.font", ("Segoe UI", 10))
        s.configure(
            "Horizontal.TProgressbar", background=ACCENT, troughcolor=PANEL_2,
            borderwidth=0, lightcolor=ACCENT, darkcolor=ACCENT, thickness=10,
        )
        s.configure(
            "Horizontal.TScale", background=PANEL, troughcolor=PANEL_2,
            bordercolor=PANEL_2, lightcolor=ACCENT, darkcolor=ACCENT,
        )
        for name in ("TCheckbutton", "TRadiobutton"):
            s.configure(
                name, background=PANEL, foreground=TEXT, indicatorbackground=PANEL_2,
                indicatorforeground=ACCENT, bordercolor=PANEL_2, lightcolor=PANEL_2,
                darkcolor=PANEL_2, focuscolor=ACCENT, padding=4,
            )
            s.map(
                name,
                background=[("active", PANEL)],
                indicatorbackground=[("selected", ACCENT), ("disabled", PANEL)],
                indicatorforeground=[("selected", "#ffffff")],
                foreground=[("disabled", MUTED)],
            )
        s.configure(
            "Vertical.TScrollbar", background=PANEL_2, troughcolor=PANEL,
            borderwidth=0, arrowcolor=MUTED, bordercolor=PANEL,
            lightcolor=PANEL_2, darkcolor=PANEL_2,
        )
        s.map("Vertical.TScrollbar", background=[("active", "#2d3242")])

    def _button(self, parent, text, cmd, primary=False, small=False, tip=None):
        """Botao com foco visivel pro teclado e area de clique grande (Fitts)."""
        bg = ACCENT if primary else PANEL_2
        hover = ACCENT_HOVER if primary else "#2d3242"
        b = tk.Button(
            parent, text=text, command=cmd, bg=bg, fg="#ffffff" if primary else TEXT,
            activebackground=hover, activeforeground="#ffffff", relief="flat",
            bd=0, cursor="hand2", takefocus=True, disabledforeground=MUTED,
            highlightthickness=2, highlightbackground=bg, highlightcolor=WARN,
            font=("Segoe UI", 10 if small else 12, "bold" if primary else "normal"),
            padx=14 if small else 30, pady=7 if small else 12,
        )
        b._bg, b._hover, b._primary = bg, hover, primary
        b.bind("<Enter>", lambda _e: str(b["state"]) == "normal" and b.config(bg=hover))
        b.bind("<Leave>", lambda _e: str(b["state"]) == "normal" and b.config(bg=bg))
        if tip:
            Tooltip(b, tip)
        return b

    def _github_link(self, parent, bg):
        """Link clicavel pro GitHub (abre no navegador padrao)."""
        lbl = tk.Label(
            parent, text=f"github.com/{GITHUB_USER}", bg=bg, fg=SIGN_COLOR, cursor="hand2",
            font=("Segoe UI", 9, "underline"), takefocus=True,
            highlightthickness=1, highlightbackground=bg, highlightcolor=WARN,
        )
        lbl.bind("<Button-1>", lambda _e: webbrowser.open(GITHUB_URL))
        lbl.bind("<Return>", lambda _e: webbrowser.open(GITHUB_URL))
        lbl.bind("<space>", lambda _e: webbrowser.open(GITHUB_URL))
        lbl.bind("<Enter>", lambda _e: lbl.config(fg="#ffffff"))
        lbl.bind("<Leave>", lambda _e: lbl.config(fg=SIGN_COLOR))
        Tooltip(lbl, "Abrir meu GitHub no navegador")
        return lbl

    def _enable(self, widget, on):
        """Liga/desliga qualquer controle mantendo o visual coerente."""
        if isinstance(widget, tk.Button):
            if on:
                widget.config(
                    state="normal", bg=widget._bg, fg="#ffffff" if widget._primary else TEXT,
                    cursor="hand2",
                )
            else:
                widget.config(state="disabled", bg=PANEL_2, fg=MUTED, cursor="arrow")
        elif isinstance(widget, tk.Entry):
            widget.config(state="normal" if on else "disabled")
        else:
            widget.state(["!disabled"] if on else ["disabled"])

    def _center(self):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        x = (self.winfo_screenwidth() - w) // 2
        y = max(0, (self.winfo_screenheight() - h) // 3)
        self.geometry(f"+{x}+{y}")

    # --------------------------------------------------------------- layout
    def _build(self):
        pad = 20

        # Cabecalho (Nielsen 2: fala a lingua do usuario) + ajuda (Nielsen 10)
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=pad, pady=(pad, 6))
        titles = tk.Frame(head, bg=BG)
        titles.pack(side="left")
        tk.Label(
            titles, text="Conversor de Imagens", bg=BG, fg=TEXT,
            font=("Segoe UI", 20, "bold"),
        ).pack(anchor="w")
        tk.Label(
            titles,
            text="Troque o formato das suas imagens ou junte tudo em um PDF.",
            bg=BG, fg=MUTED, font=("Segoe UI", 10),
        ).pack(anchor="w")
        sign = tk.Frame(titles, bg=BG)
        sign.pack(anchor="w", pady=(2, 0))
        tk.Label(
            sign, text=SIGNATURE, bg=BG, fg=SIGN_COLOR, font=("Segoe UI", 9, "italic"),
        ).pack(side="left")
        self.gh_link = self._github_link(sign, BG)
        self.gh_link.pack(side="left", padx=(10, 0))
        self.help_btn = self._button(head, "?  Ajuda (F1)", self.show_help, small=True)
        self.help_btn.pack(side="right")

        # Zona de soltar: alvo grande (Fitts)
        self.drop = tk.Label(
            self, bg=PANEL, fg=MUTED, font=("Segoe UI", 11), height=3, cursor="hand2",
            text=(
                "Arraste as imagens ou pastas pra ca\nou clique aqui pra escolher"
                if HAS_DND
                else "Clique aqui pra escolher as imagens"
            ),
        )
        self.drop.pack(fill="x", padx=pad, pady=(6, 8))
        self.drop.bind("<Button-1>", lambda _e: self.add_files())
        if HAS_DND:
            self.drop.drop_target_register(DND_FILES)
            self.drop.dnd_bind("<<Drop>>", self._on_drop)
            self.drop.dnd_bind("<<DropEnter>>", lambda _e: self.drop.config(bg=PANEL_2, fg=TEXT))
            self.drop.dnd_bind("<<DropLeave>>", lambda _e: self.drop.config(bg=PANEL, fg=MUTED))

        # Barra de acoes sobre a lista (Gestalt: acoes parecidas ficam juntas)
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=pad)
        self.btn_add = self._button(
            bar, "+ Adicionar imagens", self.add_files, small=True, tip="Ctrl+O")
        self.btn_add.pack(side="left")
        self.btn_folder = self._button(
            bar, "+ Adicionar pasta", self.add_folder, small=True, tip="Ctrl+Shift+O")
        self.btn_folder.pack(side="left", padx=8)
        self.btn_rm = self._button(
            bar, "Tirar selecionadas", self.remove_selected, small=True,
            tip="Tira da lista. Nao apaga o arquivo do computador.  (Delete)")
        self.btn_rm.pack(side="left")
        self.btn_clear = self._button(
            bar, "Limpar lista", self.clear_all, small=True,
            tip="Esvazia a lista. Nao apaga nenhum arquivo.")
        self.btn_clear.pack(side="left", padx=8)

        # Rodape e opcoes ficam presos embaixo; a lista ocupa o que sobrar.
        foot = tk.Frame(self, bg=BG)
        foot.pack(side="bottom", fill="x", padx=pad, pady=(0, pad))
        opt = tk.Frame(self, bg=PANEL)
        opt.pack(side="bottom", fill="x", padx=pad, pady=(0, 10))

        # Lista
        box = tk.Frame(self, bg=PANEL, highlightthickness=0, bd=0)
        box.pack(fill="both", expand=True, padx=pad, pady=10)
        cols = ("nome", "tipo", "tamanho", "status")
        self.tree = ttk.Treeview(box, columns=cols, show="headings", selectmode="extended")
        for c, t, w, a in (
            ("nome", "Arquivo", 300, "w"),
            ("tipo", "Tipo", 70, "center"),
            ("tamanho", "Tamanho", 90, "center"),
            ("status", "Situacao", 420, "w"),
        ):
            self.tree.heading(c, text=t, anchor=a if a != "w" else "w")
            self.tree.column(c, width=w, anchor=a, stretch=(c in ("nome", "status")))
        # Cor + icone + texto: o estado nunca depende so da cor (acessibilidade)
        self.tree.tag_configure("ok", foreground=GOOD)
        self.tree.tag_configure("erro", foreground=BAD)
        self.tree.tag_configure("busy", foreground=WARN)
        self.tree.tag_configure("muted", foreground=MUTED)
        sb = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self._on_double)
        self.tree.bind("<Button-3>", self._on_right_click)
        self.menu = tk.Menu(
            self, tearoff=0, bg=PANEL_2, fg=TEXT, activebackground=ACCENT,
            activeforeground="#ffffff", bd=0, font=("Segoe UI", 10),
        )
        self.menu.add_command(label="Mostrar na pasta", command=self._menu_show)
        self.menu.add_command(label="Abrir imagem", command=self._menu_open)
        self.menu.add_separator()
        self.menu.add_command(label="Tirar da lista", command=self.remove_selected)

        # Estado vazio: diz o que fazer em vez de mostrar uma lista em branco
        self.empty = tk.Label(
            box, bg=PANEL, fg=MUTED, font=("Segoe UI", 11), justify="center",
            text="Nenhuma imagem ainda.\n\nArraste arquivos pra ca ou clique em  + Adicionar imagens  (Ctrl+O).",
        )
        self.empty.place(relx=0.5, rely=0.55, anchor="center")

        # Opcoes (divulgacao progressiva: so aparece o que faz sentido - Hick)
        inner = tk.Frame(opt, bg=PANEL)
        inner.pack(fill="x", padx=16, pady=14)

        r1 = tk.Frame(inner, bg=PANEL)
        r1.pack(fill="x")
        tk.Label(r1, text="Converter para", bg=PANEL, fg=MUTED).pack(side="left")
        self.fmt_box = ttk.Combobox(
            r1, textvariable=self.fmt_var, values=list(FORMATS), state="readonly", width=8,
        )
        self.fmt_box.pack(side="left", padx=(8, 14))
        self.fmt_box.bind("<<ComboboxSelected>>", lambda _e: self._on_change())
        self.hint = tk.Label(r1, text="", bg=PANEL, fg=MUTED, anchor="w")
        self.hint.pack(side="left", fill="x", expand=True)

        self.extra = tk.Frame(inner, bg=PANEL)  # qualidade OU juntar PDF
        self.q_frame = tk.Frame(self.extra, bg=PANEL)
        self.q_title = tk.Label(self.q_frame, text="Qualidade", bg=PANEL, fg=MUTED)
        self.q_title.pack(side="left")
        tk.Label(self.q_frame, text=" menor arquivo", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="left", padx=(8, 4))
        self.q_scale = ttk.Scale(
            self.q_frame, from_=40, to=100, variable=self.quality_var,
            orient="horizontal", length=170, command=self._on_quality,
        )
        self.q_scale.pack(side="left")
        tk.Label(self.q_frame, text="melhor imagem ", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="left", padx=(4, 0))
        self.q_val = tk.Label(self.q_frame, text="", bg=PANEL, fg=TEXT, width=4,
                              font=("Segoe UI", 10, "bold"))
        self.q_val.pack(side="left")
        self.merge_chk = ttk.Checkbutton(
            self.extra, text="Juntar todas as imagens em um unico PDF",
            variable=self.merge_var, command=self._on_change,
        )

        r2 = tk.Frame(inner, bg=PANEL)
        r2.pack(fill="x", pady=(12, 0))
        tk.Label(r2, text="Salvar em", bg=PANEL, fg=MUTED).pack(side="left")
        ttk.Radiobutton(
            r2, text="Mesma pasta de cada imagem", variable=self.dest_mode, value="same",
            command=self._on_change,
        ).pack(side="left", padx=(8, 12))
        ttk.Radiobutton(
            r2, text="Outra pasta", variable=self.dest_mode, value="custom",
            command=self._on_change,
        ).pack(side="left")
        self.custom = tk.Frame(r2, bg=PANEL)
        self.dest_entry = tk.Entry(
            self.custom, textvariable=self.dest_dir, bg=PANEL_2, fg=TEXT,
            insertbackground=TEXT, relief="flat", font=("Segoe UI", 10),
            highlightthickness=2, highlightbackground=PANEL_2, highlightcolor=ACCENT,
        )
        self.dest_entry.pack(side="left", fill="x", expand=True, padx=8, ipady=6)
        self.dest_btn = self._button(self.custom, "Escolher...", self.pick_dest, small=True)
        self.dest_btn.pack(side="left")
        self.dest_dir.trace_add("write", lambda *_: self._refresh_summary())

        # Resumo do que vai acontecer ANTES de clicar (Nielsen 1 e 5)
        tk.Frame(inner, bg=PANEL_2, height=1).pack(fill="x", pady=(12, 8))
        self.summary = tk.Label(
            inner, textvariable=self.summary_var, bg=PANEL, fg=TEXT, anchor="w",
            justify="left", wraplength=840, font=("Segoe UI", 10),
        )
        self.summary.pack(fill="x")

        # Rodape
        prog = tk.Frame(foot, bg=BG)
        prog.pack(fill="x", pady=(0, 8))
        self.progress = ttk.Progressbar(prog, mode="determinate")
        self.progress.pack(side="left", fill="x", expand=True)
        tk.Label(prog, textvariable=self.count_var, bg=BG, fg=MUTED, width=10,
                 anchor="e").pack(side="left", padx=(10, 0))

        line = tk.Frame(foot, bg=BG)
        line.pack(fill="x")
        tk.Label(
            line, textvariable=self.status_var, bg=BG, fg=TEXT, anchor="w",
            justify="left", wraplength=400,
        ).pack(side="left", fill="x", expand=True)
        # Botao principal por ultimo e a direita: fim do fluxo de leitura
        self.go_btn = self._button(line, "Converter", self.start, primary=True, tip="Ctrl+Enter")
        self.go_btn.pack(side="right")
        self.open_chk = ttk.Checkbutton(
            line, text="Abrir a pasta no fim", variable=self.open_var,
            style="TCheckbutton",
        )
        self.open_chk.pack(side="right", padx=14)
        self.after_frame = tk.Frame(line, bg=BG)  # aparece so depois de converter
        self.btn_open = self._button(
            self.after_frame, "Abrir pasta", self.open_out, small=True,
            tip="Abre a pasta onde os arquivos foram salvos")
        self.btn_open.pack(side="left")
        self.btn_undo = self._button(
            self.after_frame, "Desfazer", self.undo, small=True,
            tip="Manda os arquivos criados agora pra Lixeira.\nSuas imagens originais nao sao tocadas.")
        self.btn_undo.pack(side="left", padx=(8, 0))

        Tooltip(self.fmt_box, "Formato dos arquivos novos")
        Tooltip(self.q_scale, "Mais pra direita = imagem melhor, arquivo maior")
        Tooltip(self.open_chk, "Abre a pasta no Explorer quando terminar")

    # ------------------------------------------------------ teclado e atalhos
    def _bind_keys(self):
        self.bind_all("<Control-o>", lambda _e: self.add_files())
        self.bind_all("<Control-O>", lambda _e: self.add_folder())
        self.bind_all("<Control-Return>", lambda _e: self.start())
        self.bind_all("<Escape>", lambda _e: self.cancel())
        self.bind_all("<F1>", lambda _e: self.show_help())
        self.tree.bind("<Delete>", lambda _e: self.remove_selected())
        self.tree.bind("<Control-a>", self._select_all)

    def _select_all(self, _e=None):
        self.tree.selection_set(self.tree.get_children())
        return "break"

    # ------------------------------------------ reacao a mudancas (feedback)
    def _on_quality(self, _v=None):
        self.q_val.config(text=str(int(float(self.quality_var.get()))))

    def _on_change(self):
        fmt = self.fmt_var.get()
        self.hint.config(text=FORMAT_HINTS.get(fmt, ""))
        self._on_quality()
        # divulgacao progressiva
        self.q_frame.pack_forget()
        self.merge_chk.pack_forget()
        self.extra.pack_forget()
        if fmt in ("JPG", "WEBP"):
            self.q_frame.pack(side="left")
            self.extra.pack(fill="x", pady=(10, 0), after=self.hint.master)
        elif fmt == "PDF":
            self.merge_chk.pack(side="left")
            self.extra.pack(fill="x", pady=(8, 0), after=self.hint.master)
        if fmt != "PDF":
            self.merge_var.set(False)
        self.custom.pack_forget()
        if self.dest_mode.get() == "custom":
            self.custom.pack(side="left", fill="x", expand=True, padx=(10, 0))
        self._refresh_summary()
        self._refresh_state()

    def _todo(self):
        fmt = self.fmt_var.get()
        if self.merge_var.get() and fmt == "PDF":
            return list(self.files) if self.merged != frozenset(self.files) else []
        return [f for f in self.files if self.done.get(f, (None,))[0] != fmt]

    def _refresh_state(self):
        if self.busy:
            return
        has = bool(self.files)
        self._enable(self.go_btn, has)
        self.empty.place(relx=0.5, rely=0.55, anchor="center") if not has else self.empty.place_forget()
        if not has:
            self.count_var.set("")

    def _refresh_summary(self):
        if self.busy:
            return
        fmt = self.fmt_var.get()
        if not self.files:
            self.summary_var.set("Adicione imagens pra comecar. Seus originais nunca sao alterados.")
            self.summary.config(fg=MUTED)
            return
        todo = self._todo()
        n = len(todo)
        custom = self.dest_mode.get() == "custom"
        if custom and not self.dest_dir.get().strip():
            self.summary_var.set("⚠  Escolha a pasta onde salvar os arquivos novos.")
            self.summary.config(fg=WARN)
            return
        where = f"na pasta {self.dest_dir.get().strip()}" if custom else "na mesma pasta de cada imagem"
        if n == 0:
            self.summary_var.set(
                f"✓  Todas as {len(self.files)} imagens da lista ja foram convertidas "
                f"pra {fmt}. Mude o formato ou adicione outras imagens.")
            self.summary.config(fg=GOOD)
            return
        if fmt == "PDF" and self.merge_var.get():
            msg = f"Vai juntar {n} imagem(ns) em 1 PDF, {where}."
        else:
            msg = f"Vai criar {n} arquivo(s) {fmt}, {where}."
        same = [f for f in todo if Path(f).suffix.lower() in SAME_EXTS.get(fmt, set())]
        if same:
            msg += f"\n⚠  {len(same)} ja esta(o) em {fmt}: vai(o) ser copiada(s) com \"(1)\" no nome."
            self.summary.config(fg=WARN)
        else:
            self.summary.config(fg=TEXT)
        self.summary_var.set(msg)

    # ----------------------------------------------------------------- lista
    def add_paths(self, paths):
        if self.busy:
            self.status_var.set("Espere a conversao terminar (ou cancele) pra adicionar mais imagens.")
            return
        imgs = collect_images(paths)
        added = 0
        for p in imgs:
            if p in self.files:
                continue
            self.files.append(p)
            try:
                size = human_size(os.path.getsize(p))
            except OSError:
                size = "?"
            self.tree.insert(
                "", "end", iid=p,
                values=(Path(p).name, Path(p).suffix.lstrip(".").upper(), size, "·  Na fila"),
            )
            added += 1
        ignored = len(imgs) < len(paths) and not any(Path(p).is_dir() for p in paths)
        if added:
            self.status_var.set(f"{added} imagem(ns) adicionada(s). Total na lista: {len(self.files)}.")
        elif paths:
            self.status_var.set(
                "Nenhuma imagem nova: o formato nao e suportado ou ela ja estava na lista."
                if ignored or not imgs else "Essas imagens ja estavam na lista.")
        self._hide_after()
        self._on_change()

    def add_files(self):
        if self.busy:
            return
        exts = " ".join(f"*{e}" for e in sorted(IN_EXTS))
        paths = filedialog.askopenfilenames(
            title="Escolha as imagens",
            filetypes=[("Imagens", exts), ("Todos os arquivos", "*.*")],
        )
        if paths:
            self.add_paths(paths)

    def add_folder(self):
        if self.busy:
            return
        d = filedialog.askdirectory(title="Escolha uma pasta com imagens")
        if d:
            self.add_paths([d])

    def _on_drop(self, event):
        self.drop.config(bg=PANEL, fg=MUTED)
        self.add_paths(self.tk.splitlist(event.data))

    def remove_selected(self):
        if self.busy:
            return
        sel = self.tree.selection()
        for iid in sel:
            self.tree.delete(iid)
            if iid in self.files:
                self.files.remove(iid)
            self.done.pop(iid, None)
            self.errors.pop(iid, None)
        if sel:
            self.status_var.set(f"{len(sel)} tirada(s) da lista (os arquivos continuam no computador).")
        self._on_change()

    def clear_all(self):
        if self.busy or not self.files:
            return
        self.tree.delete(*self.tree.get_children())
        self.files.clear()
        self.done.clear()
        self.errors.clear()
        self.merged = None
        self.progress["value"] = 0
        self.status_var.set("Lista vazia (nenhum arquivo foi apagado).")
        self._hide_after()
        self._on_change()

    def pick_dest(self):
        d = filedialog.askdirectory(title="Pasta de destino")
        if d:
            self.dest_dir.set(d)

    # ------------------------------------------- acoes de linha (reconhecimento)
    def _on_right_click(self, e):
        iid = self.tree.identify_row(e.y)
        if iid:
            if iid not in self.tree.selection():
                self.tree.selection_set(iid)
            self.menu.tk_popup(e.x_root, e.y_root)

    def _menu_show(self):
        sel = self.tree.selection()
        if sel:
            self._explorer_select(self.done.get(sel[0], (None, sel[0]))[1])

    def _menu_open(self):
        sel = self.tree.selection()
        if sel:
            self._startfile(sel[0])

    def _on_double(self, e):
        iid = self.tree.identify_row(e.y)
        if not iid:
            return
        if iid in self.errors:
            messagebox.showinfo(
                "O que aconteceu", f"{Path(iid).name}\n\n{self.tree.set(iid, 'status')[3:]}\n\n"
                f"Detalhe tecnico: {self.errors[iid]}")
        elif iid in self.done:
            self._explorer_select(self.done[iid][1])

    @staticmethod
    def _startfile(path):
        try:
            os.startfile(path)  # Windows
        except Exception:  # noqa: BLE001
            pass

    @staticmethod
    def _explorer_select(path):
        try:
            subprocess.Popen(f'explorer /select,"{os.path.abspath(path)}"')
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------- conversao
    def _set_busy(self, on):
        self.busy = on
        self.config(cursor="watch" if on else "")
        for w in (
            self.btn_add, self.btn_folder, self.btn_rm, self.btn_clear, self.dest_btn,
        ):
            self._enable(w, not on)
        for w in (self.fmt_box, self.q_scale, self.merge_chk, self.open_chk):
            self._enable(w, not on)
        for child in self.custom.master.winfo_children():
            if isinstance(child, ttk.Radiobutton):
                self._enable(child, not on)
        self._enable(self.dest_entry, not on)
        if on:
            self.go_btn.config(text="Cancelar (Esc)", command=self.cancel)
            self.go_btn.config(bg=PANEL_2, fg=BAD, activebackground="#2d3242",
                               highlightbackground=PANEL_2)
            self.go_btn._bg, self.go_btn._hover, self.go_btn._primary = PANEL_2, "#2d3242", False
        else:
            self.go_btn.config(text="Converter", command=self.start, fg="#ffffff",
                               activebackground=ACCENT_HOVER, highlightbackground=ACCENT)
            self.go_btn._bg, self.go_btn._hover, self.go_btn._primary = ACCENT, ACCENT_HOVER, True
            self.go_btn.config(bg=ACCENT)
            self.title(self.base_title)

    def start(self):
        if self.busy or str(self.go_btn["state"]) == "disabled":
            return
        if not self.files:
            self.status_var.set("Adicione pelo menos uma imagem antes de converter.")
            return
        custom = self.dest_mode.get() == "custom"
        out_dir = self.dest_dir.get().strip() if custom else None
        if custom:
            if not out_dir:
                self.status_var.set("Escolha a pasta de destino antes de converter.")
                self.dest_entry.focus_set()
                return
            try:
                os.makedirs(out_dir, exist_ok=True)
            except OSError as e:
                messagebox.showerror(
                    "Pasta de destino", "Nao consegui usar essa pasta.\n"
                    "Escolha outra pasta e tente de novo.\n\n" + str(e))
                return
        fmt = self.fmt_var.get()
        merge = self.merge_var.get() and fmt == "PDF"
        todo = self._todo()
        if not todo:
            messagebox.showinfo(
                "Conversor", f"Tudo que esta na lista ja foi convertido pra {fmt}.\n"
                "Mude o formato ou adicione outras imagens.")
            return

        self._set_busy(True)
        self._hide_after()
        self.cancel_ev.clear()
        self.run_outputs = {}
        self.run_extra = []
        self.run_rows = []
        self.progress.config(maximum=len(todo), value=0)
        self.count_var.set(f"0 de {len(todo)}")
        self.status_var.set("Convertendo... voce pode cancelar a qualquer momento.")
        self.summary_var.set("")
        for iid in todo:
            self.errors.pop(iid, None)
            self.tree.item(iid, tags=())
            self.tree.set(iid, "status", "·  Na fila")
        save_config({
            "fmt": fmt, "quality": int(self.quality_var.get()), "dest_mode": self.dest_mode.get(),
            "dest_dir": self.dest_dir.get(), "open_after": bool(self.open_var.get()),
        })
        job = dict(files=todo, all_files=list(self.files), fmt=fmt,
                   q=int(self.quality_var.get()), merge=merge, out_dir=out_dir)
        threading.Thread(target=self._worker, args=(job,), daemon=True).start()

    def cancel(self):
        if self.busy and not self.cancel_ev.is_set():
            self.cancel_ev.set()
            self.status_var.set("Cancelando... terminando o arquivo atual.")
            self.go_btn.config(text="Cancelando...", state="disabled")

    def _worker(self, job):
        ok = fail = skipped = 0
        last_dir = None
        files, fmt = job["files"], job["fmt"]
        total = len(files)

        def target_dir(src):
            return job["out_dir"] or str(Path(src).parent)

        if job["merge"]:
            good = []
            for i, f in enumerate(files, 1):
                if self.cancel_ev.is_set():
                    skipped = total - i + 1
                    for r in files[i - 1:]:
                        self.q.put(("row", r, "—  Cancelada", "muted", None))
                    break
                self.q.put(("row", f, "⏳  Lendo...", "busy", None))
                try:
                    load_image(f, "PDF").close()
                    good.append(f)
                    self.q.put(("row", f, "✓  Pronta pro PDF", "ok", i))
                except Exception as e:  # noqa: BLE001
                    fail += 1
                    self.q.put(("err", f, friendly_error(e), repr(e), i))
            if good and not self.cancel_ev.is_set():
                try:
                    last_dir = target_dir(good[0])
                    dest = merge_pdf(good, last_dir)
                    ok = len(good)
                    for f in good:
                        self.q.put(("row", f, f"✓  No PDF: {Path(dest).name}"[:70], "ok", None))
                    self.q.put(("merged", frozenset(job["all_files"]) if not fail else None,
                                dest, list(good)))
                except Exception as e:  # noqa: BLE001
                    fail += len(good)
                    ok = 0
                    for f in good:
                        self.q.put(("err", f, friendly_error(e), repr(e), None))
            elif good and self.cancel_ev.is_set():
                skipped = total - fail
                for f in good:
                    self.q.put(("row", f, "—  Cancelada", "muted", None))
        else:
            for i, f in enumerate(files, 1):
                if self.cancel_ev.is_set():
                    skipped = total - i + 1
                    for r in files[i - 1:]:
                        self.q.put(("row", r, "—  Cancelada", "muted", None))
                    break
                self.q.put(("row", f, "⏳  Convertendo...", "busy", None))
                try:
                    last_dir = target_dir(f)
                    dest = convert_one(f, last_dir, fmt, job["q"])
                    ok += 1
                    self.q.put(("row", f, f"✓  {Path(dest).name}"[:70], "ok", i))
                    self.q.put(("converted", f, fmt, dest))
                except Exception as e:  # noqa: BLE001
                    fail += 1
                    self.q.put(("err", f, friendly_error(e), repr(e), i))
        self.q.put(("done", ok, fail, skipped, last_dir, total))

    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "row":
                    _k, iid, status, tag, n = msg
                    if self.tree.exists(iid):
                        self.tree.set(iid, "status", status)
                        self.tree.item(iid, tags=(tag,))
                        if tag == "busy":
                            self.tree.see(iid)
                    if n is not None:
                        self._progress(n)
                elif kind == "err":
                    _k, iid, friendly, tech, n = msg
                    self.errors[iid] = tech
                    if self.tree.exists(iid):
                        self.tree.set(iid, "status", f"✗  {friendly}")
                        self.tree.item(iid, tags=("erro",))
                    if n is not None:
                        self._progress(n)
                elif kind == "converted":
                    _k, iid, fmt, dest = msg
                    self.done[iid] = (fmt, dest)
                    self.run_outputs[iid] = dest
                elif kind == "merged":
                    _k, fs, dest, rows = msg
                    self.merged = fs
                    self.run_extra = [dest]
                    self.run_rows = rows
                elif kind == "done":
                    self._finish(*msg[1:])
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _progress(self, n):
        self.progress["value"] = n
        total = int(float(self.progress["maximum"]))
        self.count_var.set(f"{n} de {total}")
        self.title(f"{self.base_title}  —  {n}/{total}")

    def _finish(self, ok, fail, skipped, out_dir, total):
        self._set_busy(False)
        self.progress["value"] = self.progress["maximum"] if not skipped else self.progress["value"]
        parts = [f"{ok} convertida(s)"]
        if fail:
            parts.append(f"{fail} com erro")
        if skipped:
            parts.append(f"{skipped} cancelada(s)")
        head = "Cancelado: " if skipped else "Pronto: "
        txt = head + ", ".join(parts) + "."
        if fail:
            txt += "\nDe dois cliques numa linha com ✗ pra ver o motivo. Clique em Converter pra tentar so as que falharam."
        elif skipped:
            txt += "\nClique em Converter pra continuar de onde parou."
        self.status_var.set(txt)
        self.count_var.set(f"{ok + fail} de {total}")
        self._refresh_state()
        self._refresh_summary()
        if ok:
            self.after_frame.pack(side="right", padx=(0, 14))
            self.last_dir = out_dir or getattr(self, "last_dir", None)
            if self.open_var.get() and out_dir and not skipped:
                self.open_out()

    def _hide_after(self):
        self.after_frame.pack_forget()

    def open_out(self):
        d = getattr(self, "last_dir", None)
        if d and os.path.isdir(d):
            self._startfile(d)

    def undo(self):
        """Nielsen 3: saida de emergencia. Manda o que foi criado pra Lixeira."""
        outs = list(self.run_outputs.values()) + list(self.run_extra)
        outs = [o for o in dict.fromkeys(outs) if os.path.exists(o)]
        if not outs:
            self._hide_after()
            return
        if not messagebox.askyesno(
            "Desfazer",
            f"Mandar {len(outs)} arquivo(s) criado(s) agora pra Lixeira?\n\n"
            "Suas imagens originais nao serao tocadas e voce pode restaurar pela Lixeira.",
        ):
            return
        if to_recycle_bin(outs):
            for src in list(self.run_outputs):
                self.done.pop(src, None)
            for src in list(self.run_outputs) + list(self.run_rows):
                if self.tree.exists(src):
                    self.tree.set(src, "status", "·  Na fila")
                    self.tree.item(src, tags=())
            if self.run_extra:
                self.merged = None
            self.run_outputs, self.run_extra, self.run_rows = {}, [], []
            self.status_var.set(f"Desfeito: {len(outs)} arquivo(s) foram pra Lixeira (da pra restaurar).")
            self.progress["value"] = 0
            self.count_var.set("")
            self._hide_after()
            self._on_change()
        else:
            messagebox.showwarning("Desfazer", "Nao consegui mandar pra Lixeira. Os arquivos continuam onde estavam.")

    # ------------------------------------------------------------------ ajuda
    def show_help(self):
        win = tk.Toplevel(self)
        win.title("Ajuda")
        win.configure(bg=PANEL)
        win.transient(self)
        win.resizable(False, False)
        tk.Label(win, text="Ajuda", bg=PANEL, fg=TEXT, font=("Segoe UI", 16, "bold")).pack(
            anchor="w", padx=22, pady=(18, 4))
        tk.Label(win, text=HELP_TEXT, bg=PANEL, fg=TEXT, justify="left",
                 font=("Consolas", 10)).pack(padx=22, pady=(0, 10))
        sign = tk.Frame(win, bg=PANEL)
        sign.pack(pady=(0, 10))
        tk.Label(sign, text=SIGNATURE, bg=PANEL, fg=SIGN_COLOR,
                 font=("Segoe UI", 9, "italic")).pack(side="left")
        self._github_link(sign, PANEL).pack(side="left", padx=(10, 0))
        b = self._button(win, "Entendi", win.destroy, primary=True)
        b.pack(pady=(0, 18))
        win.bind("<Escape>", lambda _e: win.destroy())
        b.focus_set()
        win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - win.winfo_width()) // 2
        y = self.winfo_rooty() + 60
        win.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _on_close(self):
        if self.busy:
            if not messagebox.askyesno(
                "Fechar", "Ainda tem conversao em andamento.\nFechar mesmo assim?"):
                return
            self.cancel_ev.set()
        self.destroy()


def main():
    app = App()
    # arquivos passados na linha de comando (ex.: "abrir com...")
    if len(sys.argv) > 1:
        app.add_paths(sys.argv[1:])
    app.mainloop()


if __name__ == "__main__":
    main()
