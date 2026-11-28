#!/usr/bin/env python3
"""Visual language of the reports: palette, styles and blocks.

This module carries no document content, only how a document looks. Content
comes from Markdown — see `markdown_pdf.py`.

Requires ReportLab, which is only needed at the human boundary. Install it in a
throwaway venv so the project's own environment stays untouched:

    python3 -m venv ~/.cache/elcamargo-ai-flow/venv
    ~/.cache/elcamargo-ai-flow/venv/bin/python -m pip install reportlab pypdfium2
"""

from __future__ import annotations

import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.platypus import (BaseDocTemplate, Frame, ListFlowable,
                                KeepTogether, ListItem, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)

# Palette --------------------------------------------------------------------

AZUL = colors.HexColor("#1F3B57")       # primary: headings, table header
AZUL_CLARO = colors.HexColor("#E8EEF4")  # zebra stripe
CINZA = colors.HexColor("#5B6770")       # secondary text
CINZA_BORDA = colors.HexColor("#C8D0D8")
VERDE = colors.HexColor("#1E7A4B")
AMBAR = colors.HexColor("#B7791F")
VERMELHO = colors.HexColor("#B02A2A")
BRANCO = colors.white

# The institutional cover. Same brand and cyan as the functional
# specification (`document_standard.py`): one brand, two layouts.
#
# The package carries NO brand of its own. The vendor's comes from
# `[documento.fornecedor]` in the project's config.toml -- `logo`, `capa` and
# `marca_cabecalho`, paths relative to the project root -- and `generate.py`
# hands it over through `definir_marca`. Absent, the cover falls back to the
# plain dark background and no mark is drawn: a document without a vendor
# logo is still a document, one with somebody else's logo is not.
MARCA: dict[str, Path | None] = {"logo": None, "capa": None,
                                 "marca_cabecalho": None}


def definir_marca(fornecedor: dict, raiz: Path | None = None) -> None:
    """Point the brand slots at the files `[documento.fornecedor]` declares."""
    for chave in MARCA:
        valor = (fornecedor or {}).get(chave)
        if not valor:
            MARCA[chave] = None
            continue
        caminho = Path(valor).expanduser()
        if not caminho.is_absolute() and raiz is not None:
            caminho = raiz / caminho
        MARCA[chave] = caminho if caminho.exists() else None


def marca(chave: str) -> Path | None:
    """The declared brand file for `chave`, or None when there is none."""
    return MARCA.get(chave)

CAPA_FUNDO = colors.HexColor("#0B1E2D")
CIANO = colors.HexColor("#22D3D8")
CINZA_CAPA = colors.HexColor("#C9D3DA")

# Callout keyword -> colour. Used by `> [!ok]` style blocks in Markdown.
CORES_CAIXA = {
    "ok": VERDE,
    "atencao": AMBAR,
    "erro": VERMELHO,
    "nota": AZUL,
}

LARGURA_UTIL = A4[0] - 40 * mm

# Styles ---------------------------------------------------------------------

_base = getSampleStyleSheet()

P = ParagraphStyle("P", parent=_base["BodyText"], fontName="Helvetica",
                   fontSize=9.5, leading=14, alignment=TA_JUSTIFY,
                   spaceAfter=5)
PB = ParagraphStyle("PB", parent=P, fontName="Helvetica-Bold")
NOTA = ParagraphStyle("NOTA", parent=P, fontSize=8, leading=11,
                      textColor=CINZA, alignment=TA_LEFT)
MONO = ParagraphStyle("MONO", parent=P, fontName="Courier", fontSize=8,
                      leading=11, alignment=TA_LEFT, backColor=AZUL_CLARO,
                      borderPadding=4, spaceBefore=4, spaceAfter=6)
H1 = ParagraphStyle("H1", parent=P, fontName="Helvetica-Bold", fontSize=14,
                    leading=18, textColor=AZUL, alignment=TA_LEFT,
                    spaceBefore=12, spaceAfter=6, keepWithNext=1)
H2 = ParagraphStyle("H2", parent=P, fontName="Helvetica-Bold", fontSize=11,
                    leading=15, textColor=AZUL, alignment=TA_LEFT,
                    spaceBefore=9, spaceAfter=4, keepWithNext=1)
H3 = ParagraphStyle("H3", parent=P, fontName="Helvetica-BoldOblique",
                    fontSize=9.5, leading=13, textColor=CINZA,
                    alignment=TA_LEFT, spaceBefore=7, spaceAfter=3,
                    keepWithNext=1)
CEL = ParagraphStyle("CEL", parent=P, fontSize=8.5, leading=11,
                     alignment=TA_LEFT, spaceAfter=0)
CEL_CAB = ParagraphStyle("CEL_CAB", parent=CEL, fontName="Helvetica-Bold",
                         textColor=BRANCO)
CAPA_TITULO = ParagraphStyle("CAPA_TITULO", parent=P, fontName="Helvetica-Bold",
                             fontSize=22, leading=27, textColor=AZUL,
                             alignment=TA_LEFT, spaceAfter=6)
CAPA_SUB = ParagraphStyle("CAPA_SUB", parent=P, fontSize=13, leading=17,
                          textColor=CINZA, alignment=TA_LEFT, spaceAfter=4)


# Blocks ---------------------------------------------------------------------


def larguras_por_conteudo(dados: list[list[str]], colunas: int,
                          minimo: float = 14 * mm) -> list[float]:
    """Distribute the available width by how much text each column carries.

    Equal columns waste the page: a `#` column holding "1".."5" does not need
    the same room as one holding a sentence. Weight by the longest cell, damped
    by a square root so one very long cell cannot starve its neighbours, then
    clamp to a floor so a narrow column stays readable.
    """
    larguras_texto = []
    for c in range(colunas):
        maior = 1
        for linha in dados:
            if c < len(linha):
                maior = max(maior, len(_sem_marcacao(str(linha[c]))))
        larguras_texto.append(maior ** 0.5)

    total = sum(larguras_texto)
    brutas = [LARGURA_UTIL * p / total for p in larguras_texto]

    # Raise anything under the floor, then take the difference back from the
    # columns that are above it, proportionally.
    faltante = sum(max(0.0, minimo - l) for l in brutas)
    if faltante:
        folgadas = [i for i, l in enumerate(brutas) if l > minimo]
        excedente = sum(brutas[i] - minimo for i in folgadas) or 1.0
        for i, l in enumerate(brutas):
            if l < minimo:
                brutas[i] = minimo
        for i in folgadas:
            brutas[i] -= faltante * (brutas[i] - minimo) / excedente
    return brutas


def _sem_marcacao(texto: str) -> str:
    """Length as the reader sees it: markup tags do not occupy the column."""
    return re.sub(r"<[^>]+>", "", texto)


def tabela(dados: list[list[str]], larguras: list[float] | None = None,
           cabecalho: bool = True) -> Table:
    """Build a table with a blue header row and zebra striping.

    `dados[0]` is the header when `cabecalho` is true. Cells are wrapped in
    Paragraphs so long text breaks instead of overflowing the column.
    """
    if not dados:
        raise ValueError("tabela() precisa de ao menos uma linha.")

    colunas = max(len(linha) for linha in dados)
    if larguras is None:
        larguras = larguras_por_conteudo(dados, colunas)

    corpo = []
    for i, linha in enumerate(dados):
        preenchida = list(linha) + [""] * (colunas - len(linha))
        estilo = CEL_CAB if (cabecalho and i == 0) else CEL
        corpo.append([Paragraph(str(c), estilo) for c in preenchida])

    t = Table(corpo, colWidths=larguras, repeatRows=1 if cabecalho else 0)
    comandos = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, CINZA_BORDA),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if cabecalho:
        comandos.append(("BACKGROUND", (0, 0), (-1, 0), AZUL))
        for i in range(2, len(corpo), 2):
            comandos.append(("BACKGROUND", (0, i), (-1, i), AZUL_CLARO))
    else:
        for i in range(1, len(corpo), 2):
            comandos.append(("BACKGROUND", (0, i), (-1, i), AZUL_CLARO))
    t.setStyle(TableStyle(comandos))
    return t


def caixa(titulo: str, paragrafos: list[str], cor=AZUL) -> Table:
    """A highlighted block: coloured left rule, tinted background."""
    conteudo = []
    if titulo:
        conteudo.append(Paragraph(titulo, ParagraphStyle(
            "CaixaTitulo", parent=PB, textColor=cor, spaceAfter=3)))
    for texto in paragrafos:
        conteudo.append(Paragraph(texto, ParagraphStyle(
            "CaixaTexto", parent=P, spaceAfter=2)))

    t = Table([[conteudo]], colWidths=[LARGURA_UTIL])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), AZUL_CLARO),
        ("LINEBEFORE", (0, 0), (0, -1), 2.5, cor),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def bullets(itens: list, ordenada: bool = False) -> ListFlowable:
    """A bullet or numbered list. Items may be strings or nested flowables."""
    elementos = []
    for item in itens:
        if isinstance(item, str):
            elementos.append(ListItem(Paragraph(item, P), leftIndent=12))
        else:
            elementos.append(ListItem(item, leftIndent=12))
    return ListFlowable(
        elementos,
        bulletType="1" if ordenada else "bullet",
        start="1" if ordenada else None,
        bulletFontName="Helvetica",
        bulletFontSize=9.5,
        leftIndent=14,
        bulletOffsetY=0,
    )


def regua() -> Table:
    """A horizontal rule, as a bottom-bordered empty row."""
    t = Table([[""]], colWidths=[LARGURA_UTIL], rowHeights=[1])
    t.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.6, CINZA_BORDA),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return t


# Document -------------------------------------------------------------------


class Doc:
    """An A4 report with a running header and numbered footer."""

    def __init__(self, rodape: str = "", titulo_pdf: str = "",
                 autor: str = "", assunto: str = "",
                 cabecalho: str = "") -> None:
        self.rodape = rodape
        self.cabecalho = cabecalho
        self.titulo_pdf = titulo_pdf
        self.autor = autor
        self.assunto = assunto
        self.flowables: list = []
        self._titulo_pendente = None
        self._capa: dict | None = None

    # -- content ----------------------------------------------------------
    #
    # A heading is held back until the block that follows it arrives, and the
    # two are then bound with KeepTogether. `keepWithNext` alone does not
    # survive every flowable type, and the failure is an orphan heading alone
    # at the foot of a page — invisible in the source, obvious to the reader.

    def add(self, flowable) -> None:
        if self._titulo_pendente is not None:
            pendente, self._titulo_pendente = self._titulo_pendente, None
            self.flowables.append(KeepTogether([pendente, flowable]))
        else:
            self.flowables.append(flowable)

    def _add_direto(self, flowable) -> None:
        """Append without consuming a pending heading (spacers, rules)."""
        self.flowables.append(flowable)

    def _liberar_titulo(self) -> None:
        if self._titulo_pendente is not None:
            self.flowables.append(self._titulo_pendente)
            self._titulo_pendente = None

    def capa(self, titulo: str, subtitulo: str = "",
             identificacao: str = "") -> None:
        self.add(Spacer(1, 45 * mm))
        self.add(Paragraph(titulo, CAPA_TITULO))
        if subtitulo:
            self.add(Paragraph(subtitulo, CAPA_SUB))
        self.add(Spacer(1, 5 * mm))
        self.add(regua())
        if identificacao:
            self.add(Spacer(1, 4 * mm))
            self.add(Paragraph(identificacao, NOTA))

    def capa_institucional(self, titulo: str, subtitulo: str = "",
                           ano: str = "", projeto: str = "",
                           cliente: str = "") -> None:
        """Page 1: the institutional cover, with no header or footer.

        Drawn straight on the canvas, so the texts are plain: no markup.
        What `capa()` lays out moves to page 2.
        """
        self._capa = {"titulo": titulo, "subtitulo": subtitulo, "ano": ano,
                      "projeto": projeto, "cliente": cliente}

    def titulo(self, texto: str) -> None:
        self._pendurar(Paragraph(texto, H1))

    def subtitulo(self, texto: str) -> None:
        self._pendurar(Paragraph(texto, H2))

    def subsubtitulo(self, texto: str) -> None:
        self._pendurar(Paragraph(texto, H3))

    def _pendurar(self, paragrafo) -> None:
        self._liberar_titulo()  # two headings in a row: the first stands alone
        self._titulo_pendente = paragrafo

    def texto(self, conteudo: str, estilo: ParagraphStyle = P) -> None:
        self.add(Paragraph(conteudo, estilo))

    def espaco(self, altura: float = 4 * mm) -> None:
        self._add_direto(Spacer(1, altura))

    def quebra(self) -> None:
        self._liberar_titulo()
        self._add_direto(PageBreak())

    # -- rendering --------------------------------------------------------

    def _desenhar_capa(self, canvas, doc) -> None:
        """Proportions read off the institutional cover, A4 portrait.

        The text block grows upward from the cyan rule, so a long title wraps
        toward the logo instead of pushing project and client off the page.
        """
        c = self._capa
        canvas.saveState()
        fundo = marca("capa")
        if fundo:
            canvas.drawImage(str(fundo), 0, 0, width=A4[0], height=A4[1],
                             preserveAspectRatio=False, mask="auto")
        else:
            canvas.setFillColor(CAPA_FUNDO)
            canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
        logo = marca("logo")
        if logo:
            img = ImageReader(str(logo))
            lw, lh = img.getSize()
            largura = 72 * mm
            altura = largura * lh / lw
            canvas.drawImage(img, (A4[0] - largura) / 2, 188 * mm - altura / 2,
                             width=largura, height=altura, mask="auto")

        direita = A4[0] - 10 * mm
        maximo = 150 * mm
        titulo = simpleSplit(c["titulo"], "Helvetica", 25, maximo)
        sub = simpleSplit(c["subtitulo"], "Helvetica", 13.5, maximo) if c["subtitulo"] else []

        regua_y = 81 * mm
        y = regua_y + 6 * mm
        canvas.setFont("Helvetica", 13.5)
        canvas.setFillColor(CINZA_CAPA)
        for linha in reversed(sub):
            canvas.drawRightString(direita, y, linha)
            y += 16
        y = y - 16 + 27 if sub else y
        canvas.setFont("Helvetica", 25)
        canvas.setFillColor(BRANCO)
        for linha in reversed(titulo):
            canvas.drawRightString(direita, y, linha)
            y += 30
        if c["ano"]:
            canvas.setFont("Helvetica", 20)
            canvas.setFillColor(CIANO)
            canvas.drawRightString(direita, y, c["ano"])

        largas = [canvas.stringWidth(x, "Helvetica", 25) for x in titulo]
        largas += [canvas.stringWidth(x, "Helvetica", 13.5) for x in sub]
        comprimento = max([103 * mm, *largas])
        canvas.setStrokeColor(CIANO)
        canvas.setLineWidth(1.2)
        canvas.line(direita - comprimento, regua_y, direita, regua_y)

        canvas.setFont("Helvetica", 14)
        canvas.setFillColor(BRANCO)
        y = 70 * mm
        for linha in (c["projeto"], c["cliente"]):
            if linha:
                canvas.drawRightString(direita, y, linha)
                y -= 10 * mm
        canvas.restoreState()

    def _decorar(self, canvas, doc) -> None:
        # With the institutional cover, page 2 is the old cover: it keeps the
        # footer, skips the header, and the numbering does not count page 1.
        antes = 1 if self._capa else 0
        pagina = doc.page - antes
        canvas.saveState()
        if self.cabecalho and pagina > 1:
            canvas.setFont("Helvetica", 7.5)
            canvas.setFillColor(CINZA)
            canvas.drawString(20 * mm, A4[1] - 13 * mm, self.cabecalho)
            canvas.setStrokeColor(CINZA_BORDA)
            canvas.setLineWidth(0.4)
            canvas.line(20 * mm, A4[1] - 15 * mm, A4[0] - 20 * mm,
                        A4[1] - 15 * mm)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(CINZA)
        if self.rodape:
            canvas.drawString(20 * mm, 12 * mm, self.rodape)
        canvas.drawRightString(A4[0] - 20 * mm, 12 * mm, f"Pagina {pagina}")
        canvas.restoreState()

    def gerar(self, destino: str) -> str:
        self._liberar_titulo()  # a heading with nothing after it still prints
        doc = BaseDocTemplate(
            destino,
            pagesize=A4,
            leftMargin=20 * mm, rightMargin=20 * mm,
            topMargin=20 * mm, bottomMargin=20 * mm,
            title=self.titulo_pdf, author=self.autor, subject=self.assunto,
        )
        frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height,
                      id="corpo")
        padrao = PageTemplate(id="padrao", frames=[frame], onPage=self._decorar)
        if not self._capa:
            doc.addPageTemplates([padrao])
            doc.build(self.flowables)
            return destino
        # The first template is page 1. Its frame holds only a 1pt spacer:
        # everything on the cover is drawn by `_desenhar_capa`.
        capa = PageTemplate(id="capa", frames=[Frame(0, 0, A4[0], A4[1],
                                                     id="capa")],
                            onPage=self._desenhar_capa)
        doc.addPageTemplates([capa, padrao])
        doc.build([NextPageTemplate("padrao"), Spacer(1, 1), PageBreak(),
                   *self.flowables])
        return destino
