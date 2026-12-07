"""Motor de geração de relatórios executivos em PDF para ciclos de QA."""

from __future__ import annotations

from datetime import datetime
import io
import logging
import os
from pathlib import Path
import tempfile
from typing import Any, Callable, Mapping, Sequence

from fpdf import FPDF
from fpdf.enums import Align, TableBordersLayout, XPos, YPos
from fpdf.fonts import FontFace
from PIL import Image
import pandas as pd
import requests

from app.services.qa_logic import (
    build_criteria_coverage_df,
    clean_text,
    clean_trimmed,
    compute_cycle_health_summary,
    soft_wrap_long_tokens,
)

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

        self.alias_nb_pages()

    def safe_text(self, value: Any, default: str = "", *, max_token_len: int = 40) -> str:
        """Normaliza texto com quebra de tokens longos e fallback de codificação."""
        text = soft_wrap_long_tokens(value, max_token_len=max_token_len, default=default)
        if self._unicode_enabled:
            return text
        return text.encode("latin-1", "replace").decode("latin-1")

    def usable_width(self) -> float:
        """Retorna a largura útil da página respeitando as margens."""
        return self.w - self.l_margin - self.r_margin

    def ensure_space(self, needed_height: float) -> None:
        """Adiciona nova página quando o espaço vertical restante é insuficiente."""
        if self.get_y() + needed_height > self.h - self.b_margin:
            self.add_page()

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
        self.line(self.l_margin, 18, self.w - self.r_margin, 18)
        self.ln(5)

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font(self.font_family_name, "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(
            0,
            10,
            self.safe_text(f"Página {self.page_no()} de {{nb}}"),
            align="C",
        )
        self.set_text_color(0, 0, 0)

    def section_header(self, title: str) -> None:
        self.ensure_space(22)
        self.ln(3)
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
        self.set_text_color(0, 0, 0)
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
) -> tuple[str | io.BytesIO | None, tuple[int, int] | None]:
    """Converte entrada de imagem para fonte aceita pelo fpdf2 e lê dimensões reais."""
    if image_input is None:
        return None, None

    if isinstance(image_input, (bytes, bytearray)):
        raw = bytes(image_input)
        with Image.open(io.BytesIO(raw)) as im:
            dims = im.size
        return io.BytesIO(raw), dims

    if isinstance(image_input, io.BytesIO):
        pos = image_input.tell()
        image_input.seek(0)
        raw = image_input.read()
        image_input.seek(pos)
        with Image.open(io.BytesIO(raw)) as im:
            dims = im.size
        buf = io.BytesIO(raw)
        buf.seek(0)
        return buf, dims

    with Image.open(image_input) as im:
        dims = im.size
    return image_input, dims


def _compute_scaled_image_box(
    dims: tuple[int, int] | None,
    max_w: float,
    max_h: float,
) -> tuple[float, float]:
    """Calcula largura e altura proporcionais respeitando limites máximos."""
    if not dims or dims[0] <= 0 or dims[1] <= 0:
        return max_w, max_w * 0.6

    img_w, img_h = float(dims[0]), float(dims[1])
    draw_w = max_w
    draw_h = draw_w * (img_h / img_w)
    if draw_h > max_h and max_h > 0:
        draw_h = max_h
        draw_w = draw_h * (img_w / img_h)
    return draw_w, draw_h


def _render_scaled_image(
    pdf: QAReport,
    image_input: str | bytes | io.BytesIO,
    *,
    max_w: float,
    extra_footer_space: float = 4.0,
) -> tuple[float, float]:
    """Renderiza imagem proporcionalmente quebrando página antes se não houver altura útil."""
    source, dims = _resolve_pdf_image_source(image_input)
    if source is None:
        return 0.0, 0.0

    largura_util = pdf.usable_width()
    usable_page_h = max(40.0, pdf.h - pdf.t_margin - pdf.b_margin - 18.0 - extra_footer_space)
    draw_w, draw_h = _compute_scaled_image_box(dims, min(max_w, largura_util), usable_page_h)
    pdf.ensure_space(draw_h + extra_footer_space)

    x_pos = pdf.l_margin + max(0.0, (largura_util - draw_w) / 2.0)
    start_y = pdf.get_y()
    pdf.image(source, x=x_pos, y=start_y, w=draw_w, h=draw_h)
    pdf.set_y(start_y + draw_h + 2.0)
    return draw_w, draw_h


def _render_cover_page(
    pdf: QAReport,
    ciclo_nome: str,
    cycle_meta: Mapping[str, Any],
    summary: Mapping[str, Any],
) -> None:
    """Renderiza a capa com fluxo vertical dinâmico sem colisões."""
    pdf.add_page()
    largura_util = pdf.usable_width()

    pdf.set_y(48)
    pdf.set_font(pdf.font_family_name, "B", 22)
    pdf.set_text_color(44, 62, 80)
    pdf.multi_cell(
        largura_util,
        12,
        pdf.safe_text("RELATÓRIO DE EXECUÇÃO DE QA", max_token_len=40),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
        align="C",
    )
    pdf.ln(5)

    projeto = clean_trimmed(cycle_meta.get("projeto"), "")
    if projeto:
        pdf.set_font(pdf.font_family_name, "B", 13)
        pdf.set_text_color(75, 76, 106)
        pdf.multi_cell(
            largura_util,
            8,
            pdf.safe_text(f"PROJETO: {projeto.upper()}", max_token_len=36),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
            align="C",
        )
        pdf.ln(2)

    pdf.set_font(pdf.font_family_name, "B", 15)
    pdf.set_text_color(60, 60, 60)
    pdf.multi_cell(
        largura_util,
        9,
        pdf.safe_text(f"CICLO: {clean_trimmed(ciclo_nome, 'Sem Título')}", max_token_len=36),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
        align="C",
    )

    status_ciclo = clean_trimmed(cycle_meta.get("status_ciclo"), "Em Andamento")
    data_ciclo = clean_trimmed(cycle_meta.get("data"), "")
    meta_line = f"Status do Ciclo: {status_ciclo}" + (f"  |  Data: {data_ciclo}" if data_ciclo else "")
    pdf.ln(3)
    pdf.set_font(pdf.font_family_name, "", 10)
    pdf.set_text_color(95, 95, 95)
    pdf.multi_cell(
        largura_util,
        6,
        pdf.safe_text(meta_line, max_token_len=40),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
        align="C",
    )

    desc_ciclo = clean_text(cycle_meta.get("descricao"), "").strip()
    if desc_ciclo:
        pdf.ln(3)
        pdf.set_font(pdf.font_family_name, "I", 10)
        pdf.set_text_color(100, 100, 100)
        pdf.multi_cell(
            largura_util,
            6,
            pdf.safe_text(desc_ciclo, max_token_len=42),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
            align="C",
        )

    pdf.ln(8)
    pdf.set_text_color(0, 0, 0)
    pdf.set_font(pdf.font_family_name, "", 9)
    heading_style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=(44, 62, 80))
    cov_text = (
        f"{summary['coverage_rate']:.1f}% ({summary['covered_crits']}/{summary['total_crits']})"
        if summary["total_crits"]
        else "0/0"
    )
    pdf.ensure_space(45)
    with pdf.table(
        width=largura_util,
        col_widths=(largura_util * 0.34, largura_util * 0.33, largura_util * 0.33),
        headings_style=heading_style,
        text_align=Align.C,
        padding=2.5,
    ) as table:
        hdr = table.row()
        hdr.cell(pdf.safe_text("Prontidão QA"))
        hdr.cell(pdf.safe_text("Execução / Aprovação"))
        hdr.cell(pdf.safe_text("Cobertura / Bugs"))

        r = table.row()
        r.cell(pdf.safe_text(str(summary["readiness_label"]), max_token_len=24))
        r.cell(
            pdf.safe_text(
                f"{summary['execution_rate']:.1f}% exec | {summary['pass_rate']:.1f}% OK "
                f"({summary['total_tests']} casos)",
                max_token_len=24,
            )
        )
        r.cell(
            pdf.safe_text(
                f"Critérios: {cov_text}\nBugs abertos: {summary['open_bugs']}",
                max_token_len=24,
            )
        )

    remaining = pdf.h - pdf.b_margin - pdf.get_y()
    if remaining >= 22:
        pdf.set_y(pdf.h - pdf.b_margin - 14)
    else:
        pdf.ln(6)

    pdf.set_font(pdf.font_family_name, "I", 10)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(
        largura_util,
        8,
        pdf.safe_text(f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
        align="C",
    )
    pdf.set_text_color(0, 0, 0)


def _render_executive_summary(
    pdf: QAReport,
    df_testes: pd.DataFrame,
    summary: Mapping[str, Any],
    img_pie_path: str | bytes | io.BytesIO | None,
    img_bar_path: str | bytes | io.BytesIO | None,
    charts_unavailable: bool,
) -> None:
    """Renderiza Sumário Executivo com KPIs, distribuição por status e gráficos."""
    pdf.add_page()
    pdf.section_header("SUMÁRIO EXECUTIVO")
    largura_util = pdf.usable_width()

    heading_style = FontFace(emphasis="BOLD", color=(44, 62, 80), fill_color=(230, 234, 238))
    pdf.set_font(pdf.font_family_name, "", 9)
    cov_label = (
        f"{summary['coverage_rate']:.1f}% ({summary['covered_crits']}/{summary['total_crits']})"
        if summary["total_crits"]
        else "Sem critérios"
    )
    with pdf.table(
        width=largura_util,
        col_widths=(largura_util * 0.5, largura_util * 0.5),
        headings_style=heading_style,
        text_align=Align.L,
        padding=2,
    ) as table:
        hdr = table.row()
        hdr.cell(pdf.safe_text("Indicador"))
        hdr.cell(pdf.safe_text("Estado Atual"))

        kpi_rows = [
            ("Prontidão para Liberação", str(summary["readiness_label"])),
            (
                "Casos de Teste / Aplicáveis",
                f"{summary['total_tests']} totais ({summary['applicable_tests']} aplicáveis)",
            ),
            (
                "Taxa de Execução",
                f"{summary['execution_rate']:.1f}% ({summary['executed_tests']}/{summary['applicable_tests']})",
            ),
            ("Taxa de Aprovação (OK)", f"{summary['pass_rate']:.1f}% ({summary['ok_tests']} OK)"),
            (
                "Falhas e Bloqueios",
                f"{summary['failed_blocked_tests']} ({summary['failed_tests']} Falha, {summary['blocked_tests']} Bloqueado)",
            ),
            ("Cobertura de Critérios (N:N)", cov_label),
            (
                "Defeitos (Bugs)",
                f"{summary['open_bugs']} abertos / {summary['total_bugs']} total ({summary['critical_open_bugs']} críticos/altos)",
            ),
        ]
        for label, value in kpi_rows:
            row = table.row()
            row.cell(pdf.safe_text(label, max_token_len=30))
            row.cell(pdf.safe_text(value, max_token_len=36))

    pdf.ln(5)

    if not df_testes.empty:
        status_series = (
            df_testes["Status"].apply(lambda v: clean_trimmed(v, "Pendente"))
            if "Status" in df_testes.columns
            else pd.Series(["Pendente"] * len(df_testes))
        )
        status_counts = status_series.value_counts()
        total_t = len(df_testes)

        pdf.set_font(pdf.font_family_name, "", 9)
        with pdf.table(
            width=largura_util,
            col_widths=(largura_util * 0.5, largura_util * 0.25, largura_util * 0.25),
            headings_style=heading_style,
            repeat_headings=1,
            text_align=(Align.L, Align.R, Align.R),
            padding=2,
        ) as table:
            hdr = table.row()
            hdr.cell(pdf.safe_text("Status de Execução"))
            hdr.cell(pdf.safe_text("Quantidade"))
            hdr.cell(pdf.safe_text("Percentual"))

            for status_name, count in status_counts.items():
                pct = (int(count) / total_t) * 100.0 if total_t else 0.0
                row = table.row()
                row.cell(pdf.safe_text(status_name, max_token_len=24))
                row.cell(str(int(count)))
                row.cell(f"{pct:.1f}%")
    else:
        pdf.set_font(pdf.font_family_name, "I", 10)
        pdf.multi_cell(
            largura_util,
            7,
            pdf.safe_text("Nenhum caso de teste registrado para este ciclo."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    if img_pie_path is not None and img_bar_path is not None:
        pdf.ln(6)
        _render_scaled_image(pdf, img_pie_path, max_w=105.0, extra_footer_space=4.0)
        pdf.ln(3)
        _render_scaled_image(pdf, img_bar_path, max_w=175.0, extra_footer_space=4.0)
    elif charts_unavailable:
        pdf.ln(4)
        pdf.set_font(pdf.font_family_name, "I", 9)
        pdf.set_text_color(120, 120, 120)
        pdf.multi_cell(
            largura_util,
            6,
            pdf.safe_text("Gráficos do dashboard indisponíveis neste ambiente de exportação."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        pdf.set_text_color(0, 0, 0)


def _render_criteria_section(
    pdf: QAReport,
    df_crits: pd.DataFrame,
    df_testes: pd.DataFrame,
    links_list: list[Mapping[str, Any]],
) -> None:
    """Renderiza tabela multi-linha de critérios com descrição integral e cobertura N:N."""
    if df_crits.empty:
        return

    pdf.add_page()
    pdf.section_header("CRITÉRIOS DE ACEITE")
    largura_util = pdf.usable_width()

    cov_df = build_criteria_coverage_df(df_crits, df_testes, links_list)
    cov_by_id = {
        clean_trimmed(row.get("ID")): row
        for _, row in cov_df.iterrows()
        if clean_trimmed(row.get("ID"))
    }

    heading_style = FontFace(emphasis="BOLD", color=(44, 62, 80), fill_color=(210, 215, 222))
    col_widths = (
        largura_util * 0.10,  # ID
        largura_util * 0.14,  # Funcionalidade
        largura_util * 0.32,  # Descrição completa
        largura_util * 0.10,  # Prioridade
        largura_util * 0.10,  # Status
        largura_util * 0.13,  # Casos Vinculados
        largura_util * 0.11,  # Status de Cobertura
    )

    pdf.set_font(pdf.font_family_name, "", 8)
    with pdf.table(
        width=largura_util,
        col_widths=col_widths,
        headings_style=heading_style,
        repeat_headings=1,
        text_align=Align.L,
        padding=1.8,
        line_height=4.5,
    ) as table:
        hdr = table.row()
        for title in (
            "ID",
            "Funcionalidade",
            "Descrição",
            "Prioridade",
            "Status",
            "Casos Vinculados",
            "Cobertura",
        ):
            hdr.cell(pdf.safe_text(title, max_token_len=14))

        for _, crit in df_crits.iterrows():
            cid = clean_trimmed(crit.get("ID"), "-")
            cov_info = cov_by_id.get(cid, {})
            linked_cases = clean_text(cov_info.get("Casos_Vinculados"), "-") or "-"
            cov_status = clean_text(cov_info.get("Status_Cobertura"), "Sem Vínculo") or "Sem Vínculo"

            row = table.row()
            row.cell(pdf.safe_text(cid, "-", max_token_len=12))
            row.cell(pdf.safe_text(crit.get("Funcionalidade"), "-", max_token_len=14))
            row.cell(pdf.safe_text(crit.get("Descricao"), "-", max_token_len=26))
            row.cell(pdf.safe_text(crit.get("Prioridade"), "-", max_token_len=12))
            row.cell(pdf.safe_text(crit.get("Status"), "Pendente", max_token_len=12))
            row.cell(pdf.safe_text(linked_cases, "-", max_token_len=14))
            row.cell(pdf.safe_text(cov_status, "Sem Vínculo", max_token_len=12))


def _render_bugs_section(
    pdf: QAReport,
    df_bugs: pd.DataFrame,
    summary: Mapping[str, Any],
) -> None:
    """Renderiza seção dedicada de indicadores e listagem completa de defeitos."""
    if df_bugs is None or df_bugs.empty:
        return

    pdf.add_page()
    pdf.section_header("DEFEITOS REGISTRADOS (BUGS)")
    largura_util = pdf.usable_width()

    pdf.set_font(pdf.font_family_name, "", 9)
    pdf.multi_cell(
        largura_util,
        6,
        pdf.safe_text(
            f"Total de defeitos: {summary['total_bugs']}  |  "
            f"Em aberto: {summary['open_bugs']}  |  "
            f"Críticos/Altos abertos: {summary['critical_open_bugs']}  |  "
            f"Integrados (Jira/Azure): {summary['integrated_bugs']}",
            max_token_len=40,
        ),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(3)

    heading_style = FontFace(emphasis="BOLD", color=(44, 62, 80), fill_color=(230, 224, 236))
    col_widths = (
        largura_util * 0.17,  # Título
        largura_util * 0.12,  # Módulo
        largura_util * 0.10,  # Prioridade
        largura_util * 0.11,  # Ambiente
        largura_util * 0.10,  # Status
        largura_util * 0.13,  # Integração / ID Externo
        largura_util * 0.27,  # Descrição
    )

    pdf.set_font(pdf.font_family_name, "", 8)
    with pdf.table(
        width=largura_util,
        col_widths=col_widths,
        headings_style=heading_style,
        repeat_headings=1,
        text_align=Align.L,
        padding=1.8,
        line_height=4.5,
    ) as table:
        hdr = table.row()
        for title in (
            "Título",
            "Módulo",
            "Prioridade",
            "Ambiente",
            "Status",
            "Integração / ID",
            "Descrição",
        ):
            hdr.cell(pdf.safe_text(title, max_token_len=14))

        for _, bug in df_bugs.iterrows():
            status_int = clean_trimmed(bug.get("status_integracao"), "Nao Integrado")
            id_ext = clean_trimmed(bug.get("id_externo"), "")
            integracao_col = f"{status_int} ({id_ext})" if id_ext else status_int

            row = table.row()
            row.cell(pdf.safe_text(bug.get("titulo"), "Sem título", max_token_len=16))
            row.cell(pdf.safe_text(bug.get("funcionalidade"), "Geral", max_token_len=14))
            row.cell(pdf.safe_text(bug.get("prioridade"), "-", max_token_len=12))
            row.cell(pdf.safe_text(bug.get("ambiente"), "-", max_token_len=12))
            row.cell(pdf.safe_text(bug.get("status"), "Novo", max_token_len=12))
            row.cell(pdf.safe_text(integracao_col, "Nao Integrado", max_token_len=14))
            row.cell(pdf.safe_text(bug.get("descricao"), "-", max_token_len=24))


def _render_test_details_section(
    pdf: QAReport,
    df_testes: pd.DataFrame,
    df_crits: pd.DataFrame,
    links_list: list[Mapping[str, Any]],
    evidences: list[Mapping[str, Any]],
    http_get: Callable[..., Any],
) -> None:
    """Renderiza detalhamento completo dos casos de teste, vínculos e evidências."""
    pdf.add_page()
    pdf.section_header("DETALHAMENTO DA EXECUÇÃO")
    largura_util = pdf.usable_width()

    if df_testes.empty:
        pdf.set_font(pdf.font_family_name, "I", 10)
        pdf.cell(
            0,
            8,
            pdf.safe_text("Nenhum caso de teste executado neste ciclo."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        return

    crit_info_by_id: dict[str, str] = {}
    if not df_crits.empty and "ID" in df_crits.columns:
        for _, crow in df_crits.iterrows():
            cid = clean_trimmed(crow.get("ID"))
            if not cid:
                continue
            cfunc = clean_trimmed(crow.get("Funcionalidade"), "")
            cdesc = clean_trimmed(crow.get("Descricao"), "")
            label = f"{cid} ({cfunc})" if cfunc else cid
            if cdesc:
                label = f"{label}: {cdesc}"
            crit_info_by_id[cid] = label

    crits_by_test: dict[str, list[str]] = {}
    for link in links_list:
        tid = clean_trimmed(link.get("test_id"))
        cid = clean_trimmed(link.get("crit_id"))
        if tid and cid:
            bucket = crits_by_test.setdefault(tid, [])
            if cid not in bucket:
                bucket.append(cid)

    for _, row in df_testes.iterrows():
        pdf.ensure_space(45)

        test_id = clean_trimmed(row.get("ID"), "-")
        titulo = clean_text(row.get("Titulo"), "Sem título")
        funcionalidade = clean_trimmed(row.get("Funcionalidade"), "Sem Módulo")
        status = clean_trimmed(row.get("Status"), "Pendente")

        pdf.set_font(pdf.font_family_name, "B", 11)
        pdf.set_fill_color(44, 62, 80)
        pdf.set_text_color(255, 255, 255)
        pdf.multi_cell(
            largura_util,
            7,
            pdf.safe_text(f" {test_id} | {titulo}", max_token_len=42),
            fill=True,
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

        status_color = (75, 76, 106)
        if status == "OK":
            status_color = (30, 130, 76)
        elif status in {"Falha", "Bloqueado"}:
            status_color = (120, 0, 150)

        pdf.set_text_color(0, 0, 0)
        pdf.set_font(pdf.font_family_name, "B", 9)
        with pdf.table(
            width=largura_util,
            col_widths=(largura_util * 0.65, largura_util * 0.35),
            first_row_as_headings=False,
            borders_layout=TableBordersLayout.HORIZONTAL_LINES,
            text_align=Align.L,
            padding=1.8,
        ) as meta_tbl:
            mrow = meta_tbl.row()
            mrow.cell(pdf.safe_text(f"MÓDULO: {funcionalidade}", max_token_len=28))
            mrow.cell(
                pdf.safe_text(f"STATUS: {status}", max_token_len=18),
                style=FontFace(emphasis="BOLD", color=status_color),
            )

        pdf.set_text_color(0, 0, 0)

        linked_cids = sorted(crits_by_test.get(test_id, []))
        if linked_cids:
            pdf.ln(1.5)
            pdf.set_font(pdf.font_family_name, "B", 9)
            pdf.set_x(pdf.l_margin)
            pdf.cell(largura_util, 6, pdf.safe_text("Critérios Vinculados:"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font(pdf.font_family_name, "", 8.5)
            for cid in linked_cids:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(
                    largura_util,
                    4.8,
                    pdf.safe_text(f"• {crit_info_by_id.get(cid, cid)}", max_token_len=42),
                    new_x=XPos.LMARGIN,
                    new_y=YPos.NEXT,
                )

        pdf.ln(1.5)
        pdf.set_font(pdf.font_family_name, "B", 9)
        pdf.set_x(pdf.l_margin)
        pdf.cell(largura_util, 6, pdf.safe_text("Passos:"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font(pdf.font_family_name, "", 9)
        texto_passos = clean_text(row.get("Passos"), "") or "N/A"
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            largura_util,
            5,
            pdf.safe_text(texto_passos, max_token_len=42),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

        pdf.ln(1)
        pdf.set_font(pdf.font_family_name, "B", 9)
        pdf.set_x(pdf.l_margin)
        pdf.cell(largura_util, 6, pdf.safe_text("Resultado Esperado:"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font(pdf.font_family_name, "", 9)
        texto_esperado = clean_text(row.get("Esperado"), "") or "N/A"
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            largura_util,
            5,
            pdf.safe_text(texto_esperado, max_token_len=42),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

        obs_text = clean_text(row.get("Observacao"), "")
        if obs_text.strip():
            pdf.ln(1.5)
            pdf.set_font(pdf.font_family_name, "I", 9)
            pdf.set_text_color(150, 0, 0)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(
                largura_util,
                5,
                pdf.safe_text(f"Obs: {obs_text}", max_token_len=42),
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
            pdf.set_text_color(0, 0, 0)

        current_evs = [
            ev
            for ev in evidences
            if clean_trimmed(ev.get("test_id")) == test_id and ev.get("caminho")
        ]
        if current_evs:
            pdf.ln(2.5)
            for idx, ev in enumerate(current_evs, start=1):
                url = str(ev.get("caminho"))
                ev_name = url.rstrip("/").split("/")[-1].split("?")[0] or f"evidencia_{idx}"
                ev_date = clean_trimmed(ev.get("data"), "")
                tmp_path: str | None = None
                try:
                    tmp_path = _download_evidence_image(url, http_get=http_get)
                    _render_scaled_image(pdf, tmp_path, max_w=140.0, extra_footer_space=9.0)
                    caption = f"Evidência {idx}: {ev_name}" + (f" ({ev_date})" if ev_date else "")
                    pdf.set_font(pdf.font_family_name, "I", 8)
                    pdf.set_text_color(95, 95, 95)
                    pdf.multi_cell(
                        largura_util,
                        4.5,
                        pdf.safe_text(caption, max_token_len=42),
                        new_x=XPos.LMARGIN,
                        new_y=YPos.NEXT,
                        align="C",
                    )
                    pdf.set_text_color(0, 0, 0)
                    pdf.ln(2)
                except Exception:
                    logger.warning("Não foi possível incorporar evidência no PDF: %s", url, exc_info=True)
                    pdf.set_font(pdf.font_family_name, "I", 8)
                    pdf.set_text_color(120, 40, 40)
                    pdf.set_x(pdf.l_margin)
                    pdf.multi_cell(
                        largura_util,
                        5,
                        pdf.safe_text(
                            f"[Evidência anexada, mas não pôde ser carregada no PDF] ({ev_name})",
                            max_token_len=42,
                        ),
                        new_x=XPos.LMARGIN,
                        new_y=YPos.NEXT,
                    )
                    pdf.set_text_color(0, 0, 0)
                finally:
                    if tmp_path and os.path.exists(tmp_path):
                        os.unlink(tmp_path)

        pdf.ln(6)


def gerar_pdf_completo(
    ciclo_nome: str,
    df_testes: pd.DataFrame,
    df_crits: pd.DataFrame,
    evs_data: Sequence[dict[str, Any]] | None = None,
    img_pie_path: str | bytes | io.BytesIO | None = None,
    img_bar_path: str | bytes | io.BytesIO | None = None,
    http_get: Callable[..., Any] = requests.get,
    charts_unavailable: bool = False,
    df_bugs: pd.DataFrame | None = None,
    links: Sequence[Mapping[str, Any]] | None = None,
    cycle_meta: Mapping[str, Any] | None = None,
) -> bytes:
    """Gera o relatório completo de execução em PDF sem acesso direto ao banco."""
    pdf = QAReport()
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=20)

    evidences = list(evs_data or [])
    df_testes = df_testes if df_testes is not None else pd.DataFrame()
    df_crits = df_crits if df_crits is not None else pd.DataFrame()
    df_bugs_norm = df_bugs if df_bugs is not None else pd.DataFrame()
    links_list = list(links or [])
    meta = dict(cycle_meta or {})

    summary = compute_cycle_health_summary(df_testes, df_crits, links_list, df_bugs_norm)

    _render_cover_page(pdf, ciclo_nome, meta, summary)
    _render_executive_summary(
        pdf,
        df_testes,
        summary,
        img_pie_path,
        img_bar_path,
        charts_unavailable,
    )
    _render_criteria_section(pdf, df_crits, df_testes, links_list)
    _render_bugs_section(pdf, df_bugs_norm, summary)
    _render_test_details_section(pdf, df_testes, df_crits, links_list, evidences, http_get)

    return bytes(pdf.output())
