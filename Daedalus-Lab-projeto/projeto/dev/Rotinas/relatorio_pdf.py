"""Converte o relatório final (Markdown) em HTML para a tela e em PDF para download (xhtml2pdf)."""
######################### BIBLIOTECAS ###################################
import html
import re
from io import BytesIO
from pathlib import Path

import markdown
from xhtml2pdf import pisa
#########################################################################

# Fontes TrueType com acentos e símbolos (≤, ≥, —, ·); a primeira encontrada é usada no PDF.
FONTES = [
    (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
    (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
]

ESTILO_PDF = """
@page { size: a4; margin: 1.8cm 1.6cm; }
body { font-family: %(fonte)s; font-size: 10pt; color: #1f2933; line-height: 1.35; }
h1 { font-size: 18pt; color: #12355b; }
h2 { font-size: 14pt; color: #12355b; border-bottom: 1px solid #c5d3e0; padding-bottom: 2px; margin-top: 14pt; }
h3 { font-size: 11.5pt; color: #1d4e89; margin-top: 10pt; }
table { border: 1px solid #c5d3e0; margin: 4pt 0 8pt 0; }
th { background-color: #e8eef5; padding: 3pt; text-align: left; }
td { padding: 3pt; border-top: 1px solid #e1e8f0; }
blockquote { background-color: #fff7e6; border-left: 3px solid #f0ad4e; padding: 4pt 8pt; margin: 6pt 0; }
a { color: #1d4e89; }
"""


_TAG_HTML = re.compile(r"<(?!(?:https?://|mailto:)[^\s<>]+>)")
_LINK_INSEGURO = re.compile(r'(href|src)="\s*(?!https?:|mailto:|#)[^"]*"', re.IGNORECASE)


def em_html(texto_md: str) -> str:
    """HTML do Markdown sem HTML embutido: "<" vira texto (exceto links <https://...>) e só links http(s), mailto e âncoras são mantidos."""
    gerado = markdown.markdown(_TAG_HTML.sub("&lt;", texto_md.replace("&", "&amp;")), extensions=["tables", "sane_lists"])
    return _LINK_INSEGURO.sub(r'\1="#"', gerado)


def texto_html(texto: str) -> str:
    """Texto puro (ex.: mensagem do usuário) escapado para HTML."""
    return html.escape(texto).replace("\n", "<br>")


def _fonte_css() -> tuple[str, str]:
    for normal, negrito in FONTES:
        if normal.is_file() and negrito.is_file():
            css = (f"@font-face {{ font-family: Relatorio; src: url('{normal.as_posix()}'); }}\n"
                   f"@font-face {{ font-family: Relatorio; font-weight: bold; src: url('{negrito.as_posix()}'); }}\n")
            return css, "Relatorio"
    return "", "Helvetica"


def gerar_pdf(texto_md: str) -> bytes:
    """PDF (bytes) do relatório em Markdown."""
    css_fonte, fonte = _fonte_css()
    html = (f"<html><head><meta charset='utf-8'><style>{css_fonte}{ESTILO_PDF % {'fonte': fonte}}</style></head>"
            f"<body>{em_html(texto_md)}</body></html>")
    saida = BytesIO()
    resultado = pisa.CreatePDF(html, dest=saida, encoding="utf-8")
    if resultado.err:
        raise RuntimeError("Não foi possível gerar o PDF do relatório.")
    return saida.getvalue()
