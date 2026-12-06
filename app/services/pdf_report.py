"""Motor de geração de relatórios executivos em PDF para ciclos de QA."""

from __future__ import annotations

from datetime import datetime
import io
import logging
import os
from pathlib import Path
import tempfile
from typing import Any, Callable, Sequence

from fpdf import FPDF
from fpdf.enums import XPos, YPos
import pandas as pd
import requests

from app.services.qa_logic import clean_text

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_FONT_SEARCH_DIRS = (
    _PROJECT_ROOT / "assets" / "fonts",
    Path("/usr/share/fonts/truetype/dejavu"),
)
_FONT_FILES = {
    "": "DejaVuSans.ttf",
    "B": "DejaVuSans-Bold.ttf",
    "I": "DejaVuSans-Oblique.ttf",
}


def _resolve_dejavu_font_dir() -> Path | None:
    """Retorna o primeiro diretório que contenha todos os estilos DejaVuSans TTF."""
    for directory in _FONT_SEARCH_DIRS:
        if all((directory / fname).is_file() for fname in _FONT_FILES.values()):
            return directory
    return None


class QAReport(FPDF):
    """Documento PDF padronizado para relatórios de execução de QA."""

    def __init__(self) -> None:
        super().__init__()
        self.font_family_name = "helvetica"
        self._unicode_enabled = False

        font_dir = _resolve_dejavu_font_dir()
        if font_dir is not None:
            for style, filename in _FONT_FILES.items():
                self.add_font("DejaVu", style, str(font_dir / filename))
            self.font_family_name = "DejaVu"
            self._unicode_enabled = True

    def safe_text(self, value: Any, default: str = "") -> str:
        """Normaliza texto para escrita no PDF evitando falhas de codificação."""
        text = clean_text(value, default)
        if self._unicode_enabled:
            return text
        return text.encode("latin-1", "replace").decode("latin-1")

    def header(self) -> None:
        self.set_font(self.font_family_name, "B", 10)
        self.set_text_color(100, 100, 100)
        self.cell(
            0,
            10,
            self.safe_text("SISTEMA DE GOVERNANÇA DE QA - RELATÓRIO DE EXECUÇÃO"),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
            align="L",
        )
        self.line(15, 18, 195, 18)
        self.ln(5)

    def section_header(self, title: str) -> None:
        self.ln(5)
        self.set_font(self.font_family_name, "B", 12)
        self.set_fill_color(245, 247, 249)
        self.set_text_color(44, 62, 80)
        self.cell(
            0,
            10,
            self.safe_text(f" {title.upper()}"),
            fill=True,
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
            align="L",
        )
        self.ln(3)


def _guess_image_suffix(url: str, content_type: str | None) -> str:
    """Determina extensão de arquivo de imagem com base no Content-Type ou URL."""
    ct = (content_type or "").lower()
    if "jpeg" in ct or "jpg" in ct:
        return ".jpg"
    if "png" in ct:
        return ".png"
    lower_url = url.lower().split("?")[0]
    if lower_url.endswith((".jpg", ".jpeg")):
        return ".jpg"
    return ".png"


def _download_evidence_image(
    url: str,
    http_get: Callable[..., Any],
) -> str:
    """Baixa imagem de evidência validando HTTP status e Content-Type, retornando caminho temporário."""
    response = http_get(url, timeout=10)
    response.raise_for_status()
    headers = getattr(response, "headers", {}) or {}
    content_type = headers.get("Content-Type") or headers.get("content-type")
    if content_type and not content_type.lower().startswith("image/"):
        raise ValueError(f"Content-Type inválido para imagem: {content_type}")

    suffix = _guess_image_suffix(url, content_type)
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(response.content)
        return tmp.name


def _resolve_pdf_image_source(
    image_input: str | bytes | io.BytesIO | None,
) -> str | io.BytesIO | None:
    """Converte caminho ou buffer de imagem em fonte aceita pelo fpdf2."""
    if image_input is None:
        return None
    if isinstance(image_input, (bytes, bytearray)):
        return io.BytesIO(bytes(image_input))
    if isinstance(image_input, io.BytesIO):
        image_input.seek(0)
        return image_input
    return image_input


def gerar_pdf_completo(
    ciclo_nome: str,
    df_testes: pd.DataFrame,
    df_crits: pd.DataFrame,
    evs_data: Sequence[dict[str, Any]] | None = None,
    img_pie_path: str | bytes | io.BytesIO | None = None,
    img_bar_path: str | bytes | io.BytesIO | None = None,
    http_get: Callable[..., Any] = requests.get,
    charts_unavailable: bool = False,
) -> bytes:
    """Gera o relatório completo de execução em PDF sem acesso direto ao banco."""
    pdf = QAReport()
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=20)
    evidences = list(evs_data or [])
    df_testes = df_testes if df_testes is not None else pd.DataFrame()
    df_crits = df_crits if df_crits is not None else pd.DataFrame()

    # --- PÁGINA 1: CAPA ---
    pdf.add_page()
    pdf.set_y(80)
    pdf.set_font(pdf.font_family_name, "B", 24)
    pdf.set_text_color(44, 62, 80)
    pdf.cell(
        0,
        20,
        pdf.safe_text("RELATÓRIO DE EXECUÇÃO DE QA"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
        align="C",
    )

    pdf.set_font(pdf.font_family_name, "B", 16)
    pdf.set_text_color(100, 100, 100)
    pdf.multi_cell(
        0,
        10,
        pdf.safe_text(f"PROJETO: {clean_text(ciclo_nome, 'Sem Título').upper()}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
        align="C",
    )

    pdf.set_y(250)
    pdf.set_font(pdf.font_family_name, "I", 10)
    pdf.cell(
        0,
        10,
        pdf.safe_text(f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}"),
        align="C",
    )

    # --- PÁGINA 2: DASHBOARD & RESUMO ---
    pdf.add_page()
    pdf.section_header("SUMÁRIO EXECUTIVO")

    if not df_testes.empty and "Status" in df_testes.columns:
        status_counts = df_testes["Status"].value_counts()
        pdf.set_font(pdf.font_family_name, "B", 10)
        pdf.set_fill_color(230, 230, 230)
        pdf.cell(90, 8, pdf.safe_text("Status"), border=1, fill=True)
        pdf.cell(
            90,
            8,
            pdf.safe_text("Quantidade"),
            border=1,
            fill=True,
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

        pdf.set_font(pdf.font_family_name, "", 10)
        for status, count in status_counts.items():
            pdf.cell(90, 8, pdf.safe_text(f" {status}"), border=1)
            pdf.cell(
                90,
                8,
                pdf.safe_text(f" {count}"),
                border=1,
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
    else:
        pdf.set_font(pdf.font_family_name, "I", 10)
        pdf.cell(
            0,
            8,
            pdf.safe_text("Nenhum caso de teste registrado para este ciclo."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    pie_source = _resolve_pdf_image_source(img_pie_path)
    bar_source = _resolve_pdf_image_source(img_bar_path)
    if pie_source is not None and bar_source is not None:
        pdf.ln(10)
        pdf.image(pie_source, x=55, w=100)
        pdf.ln(5)
        pdf.image(bar_source, x=20, w=170)
    elif charts_unavailable:
        pdf.ln(4)
        pdf.set_font(pdf.font_family_name, "I", 9)
        pdf.set_text_color(120, 120, 120)
        pdf.multi_cell(
            0,
            6,
            pdf.safe_text("Gráficos do dashboard indisponíveis neste ambiente de exportação."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        pdf.set_text_color(0, 0, 0)

    # --- PÁGINA 3: CRITÉRIOS DE ACEITE ---
    if not df_crits.empty:
        pdf.add_page()
        pdf.section_header("CRITÉRIOS DE ACEITE")
        pdf.set_font(pdf.font_family_name, "B", 9)
        pdf.set_fill_color(200, 205, 210)
        pdf.cell(25, 8, "ID", border=1, fill=True)
        pdf.cell(100, 8, pdf.safe_text("Descrição"), border=1, fill=True)
        pdf.cell(30, 8, "Prioridade", border=1, fill=True)
        pdf.cell(25, 8, "Status", border=1, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font(pdf.font_family_name, "", 8)
        for _, crit in df_crits.iterrows():
            desc = clean_text(crit.get("Descricao"), "")
            desc_short = f"{desc[:57]}..." if len(desc) > 60 else desc
            pdf.cell(25, 7, pdf.safe_text(f" {clean_text(crit.get('ID'))}"), border=1)
            pdf.cell(100, 7, pdf.safe_text(f" {desc_short}"), border=1)
            pdf.cell(30, 7, pdf.safe_text(f" {clean_text(crit.get('Prioridade'))}"), border=1)
            pdf.cell(
                25,
                7,
                pdf.safe_text(f" {clean_text(crit.get('Status'))}"),
                border=1,
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )

    # --- DETALHAMENTO DOS TESTES ---
    pdf.add_page()
    pdf.section_header("DETALHAMENTO DA EXECUÇÃO")
    largura_util = pdf.w - pdf.l_margin - pdf.r_margin

    if df_testes.empty:
        pdf.set_font(pdf.font_family_name, "I", 10)
        pdf.cell(
            0,
            8,
            pdf.safe_text("Nenhum caso de teste executado neste ciclo."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        return bytes(pdf.output())

    for _, row in df_testes.iterrows():
        if pdf.get_y() > 230:
            pdf.add_page()

        test_id = clean_text(row.get("ID"), "-")
        titulo = clean_text(row.get("Titulo"), "Sem título")
        funcionalidade = clean_text(row.get("Funcionalidade"), "N/A")
        status = clean_text(row.get("Status"), "Pendente")

        pdf.set_font(pdf.font_family_name, "B", 11)
        pdf.set_fill_color(44, 62, 80)
        pdf.set_text_color(255, 255, 255)
        pdf.multi_cell(
            largura_util,
            8,
            pdf.safe_text(f" {test_id} | {titulo}"),
            fill=True,
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

        pdf.set_text_color(0, 0, 0)
        pdf.set_font(pdf.font_family_name, "B", 9)
        pdf.cell(largura_util * 0.5, 8, pdf.safe_text(f" MÓDULO: {funcionalidade}"), border="B")

        status_color = (75, 76, 106)
        if status == "OK":
            status_color = (30, 130, 76)
        elif status == "Falha":
            status_color = (120, 0, 150)

        pdf.set_text_color(*status_color)
        pdf.cell(
            largura_util * 0.5,
            8,
            pdf.safe_text(f" STATUS: {status}"),
            border="B",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

        pdf.set_text_color(0, 0, 0)
        pdf.ln(2)
        pdf.set_font(pdf.font_family_name, "B", 9)
        pdf.set_x(pdf.l_margin)
        pdf.cell(largura_util, 7, "Passos:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font(pdf.font_family_name, "", 9)
        texto_passos = clean_text(row.get("Passos"), "") or "N/A"
        pdf.multi_cell(
            largura_util,
            5,
            pdf.safe_text(texto_passos),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

        pdf.ln(1)
        pdf.set_font(pdf.font_family_name, "B", 9)
        pdf.set_x(pdf.l_margin)
        pdf.cell(largura_util, 7, "Resultado Esperado:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font(pdf.font_family_name, "", 9)
        texto_esperado = clean_text(row.get("Esperado"), "") or "N/A"
        pdf.multi_cell(
            largura_util,
            5,
            pdf.safe_text(texto_esperado),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

        obs_text = clean_text(row.get("Observacao"), "")
        if obs_text.strip():
            pdf.ln(2)
            pdf.set_font(pdf.font_family_name, "I", 9)
            pdf.set_text_color(150, 0, 0)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(
                largura_util,
                5,
                pdf.safe_text(f"Obs: {obs_text}"),
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
            pdf.set_text_color(0, 0, 0)

        current_evs = [e.get("caminho") for e in evidences if e.get("test_id") == test_id and e.get("caminho")]
        if current_evs:
            pdf.ln(3)
            for url in current_evs:
                tmp_path: str | None = None
                try:
                    tmp_path = _download_evidence_image(url, http_get=http_get)
                    if pdf.get_y() > 210:
                        pdf.add_page()
                    pdf.image(tmp_path, x=35, w=140)
                    pdf.ln(2)
                except Exception:
                    logger.warning("Não foi possível incorporar evidência no PDF: %s", url, exc_info=True)
                    pdf.set_font(pdf.font_family_name, "I", 8)
                    pdf.cell(
                        largura_util,
                        5,
                        pdf.safe_text(" [Evidência anexada, mas não pôde ser carregada no PDF] "),
                        new_x=XPos.LMARGIN,
                        new_y=YPos.NEXT,
                    )
                finally:
                    if tmp_path and os.path.exists(tmp_path):
                        os.unlink(tmp_path)

        pdf.ln(10)

    return bytes(pdf.output())
