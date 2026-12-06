"""Serviço puro para parsing, validação e resolução de duplicidades em importação em lote."""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import io
import json
import os
import unicodedata
from typing import Any, Iterable, Literal, Mapping

import pandas as pd

from app.config import (
    CRITERIOS_COLUMNS,
    PRIORIDADE_OPCOES,
    STATUS_OPCOES,
    TESTES_COLUMNS,
)
from app.services.qa_logic import clean_text, clean_trimmed, compute_next_auto_id

ImportKind = Literal["criteria", "tests"]
DuplicateStrategy = Literal["skip", "overwrite", "rename"]

_CRITERIA_ALIASES: dict[str, str] = {
    "id": "ID",
    "crit_id": "ID",
    "codigo": "ID",
    "funcionalidade": "Funcionalidade",
    "modulo": "Funcionalidade",
    "descricao": "Descricao",
    "criterio": "Descricao",
    "description": "Descricao",
    "tipo": "Tipo",
    "type": "Tipo",
    "prioridade": "Prioridade",
    "priority": "Prioridade",
    "responsavel": "Responsavel",
    "owner": "Responsavel",
    "status": "Status",
}

_TESTS_ALIASES: dict[str, str] = {
    "id": "ID",
    "test_id": "ID",
    "codigo": "ID",
    "funcionalidade": "Funcionalidade",
    "modulo": "Funcionalidade",
    "titulo": "Titulo",
    "title": "Titulo",
    "nome": "Titulo",
    "caso": "Titulo",
    "passos": "Passos",
    "steps": "Passos",
    "esperado": "Esperado",
    "resultado_esperado": "Esperado",
    "expected": "Esperado",
    "status": "Status",
    "observacao": "Observacao",
    "obs": "Observacao",
    "notes": "Observacao",
}


@dataclass
class ImportResult:
    """Resultado estruturado da leitura e validação de um lote importado."""

    preview_df: pd.DataFrame
    to_insert: list[dict[str, Any]] = field(default_factory=list)
    to_update: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    duplicate_ids: list[str] = field(default_factory=list)
    summary: dict[str, int] = field(
        default_factory=lambda: {"to_insert": 0, "to_update": 0, "skipped": 0, "renamed": 0}
    )


def _normalize_header(name: Any) -> str:
    raw = clean_trimmed(name).lower()
    ascii_text = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    return ascii_text.replace(" ", "_").replace("-", "_")


def _read_raw_dataframe(filename: str, content: bytes) -> pd.DataFrame:
    if not content:
        raise ValueError("O arquivo enviado está vazio.")

    _, ext = os.path.splitext((filename or "").strip().lower())
    if ext == ".csv":
        decoded: str | None = None
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                decoded = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if decoded is None:
            raise ValueError("Não foi possível decodificar o arquivo CSV.")
        sample = decoded[:2048]
        sep = ","
        try:
            sep = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
        except csv.Error:
            sep = ";" if sample.count(";") > sample.count(",") else ","
        return pd.read_csv(io.StringIO(decoded), sep=sep, dtype=str, keep_default_na=False)

    if ext == ".json":
        try:
            parsed = json.loads(content.decode("utf-8-sig"))
        except Exception as exc:
            raise ValueError(f"JSON inválido: {exc}") from exc
        if isinstance(parsed, dict):
            for key in ("items", "data", "rows", "records"):
                if isinstance(parsed.get(key), list):
                    parsed = parsed[key]
                    break
        if not isinstance(parsed, list) or not all(isinstance(item, Mapping) for item in parsed):
            raise ValueError("O JSON deve conter uma lista de objetos ou {'items': [...]}.")
        return pd.DataFrame(parsed)

    if ext == ".xlsx":
        try:
            return pd.read_excel(io.BytesIO(content), engine="openpyxl", dtype=str, keep_default_na=False)
        except ImportError as exc:
            raise ValueError("Suporte a .xlsx indisponível (instale openpyxl).") from exc
        except Exception as exc:
            raise ValueError(f"Planilha .xlsx inválida: {exc}") from exc

    raise ValueError("Formato não suportado. Utilize arquivos .csv, .json ou .xlsx.")


def _canonicalize_columns(df_raw: pd.DataFrame, aliases: Mapping[str, str]) -> pd.DataFrame:
    renamed: dict[Any, str] = {}
    for col in df_raw.columns:
        norm = _normalize_header(col)
        if norm in aliases:
            renamed[col] = aliases[norm]
    return df_raw.rename(columns=renamed)


def parse_import_file(
    filename: str,
    content: bytes,
    kind: ImportKind,
    exec_id: int,
    existing_ids: Iterable[Any] = (),
    duplicate_strategy: DuplicateStrategy = "skip",
) -> ImportResult:
    """Interpreta CSV/JSON/XLSX, valida campos obrigatórios e resolve duplicidades."""
    ui_cols = CRITERIOS_COLUMNS if kind == "criteria" else TESTES_COLUMNS
    aliases = _CRITERIA_ALIASES if kind == "criteria" else _TESTS_ALIASES
    prefix = "CA" if kind == "criteria" else "CT"
    required_col = "Descricao" if kind == "criteria" else "Titulo"
    required_label = "Descrição" if kind == "criteria" else "Título"

    try:
        raw_df = _read_raw_dataframe(filename, content)
    except ValueError as exc:
        return ImportResult(preview_df=pd.DataFrame(columns=ui_cols), errors=[str(exc)])

    if raw_df.empty:
        return ImportResult(
            preview_df=pd.DataFrame(columns=ui_cols),
            errors=["O arquivo não possui registros para importar."],
        )

    df = _canonicalize_columns(raw_df, aliases)
    if required_col not in df.columns:
        return ImportResult(
            preview_df=pd.DataFrame(columns=ui_cols),
            errors=[f"Coluna obrigatória ausente: '{required_label}' ({required_col})."],
        )

    existing_set = {clean_trimmed(item) for item in existing_ids if clean_trimmed(item)}
    known_ids = list(existing_set)
    file_seen_ids: set[str] = set()
    errors: list[str] = []
    preview_rows: list[dict[str, str]] = []
    to_insert: list[dict[str, Any]] = []
    to_update: list[dict[str, Any]] = []
    duplicate_ids: list[str] = []
    summary = {"to_insert": 0, "to_update": 0, "skipped": 0, "renamed": 0}

    for idx, row in df.iterrows():
        line_num = int(idx) + 1 if isinstance(idx, int) else 1
        req_val = clean_trimmed(row.get(required_col))
        if not req_val:
            errors.append(f"Linha {line_num}: o campo obrigatório '{required_label}' está vazio.")
            continue

        explicit_id = clean_trimmed(row.get("ID"))
        if explicit_id:
            if explicit_id in file_seen_ids:
                errors.append(f"Linha {line_num}: ID '{explicit_id}' duplicado dentro do arquivo.")
                continue
            file_seen_ids.add(explicit_id)

        raw_status = clean_trimmed(row.get("Status"), "Pendente")
        if raw_status not in STATUS_OPCOES:
            errors.append(
                f"Linha {line_num}: Status '{raw_status}' inválido (use {', '.join(STATUS_OPCOES)})."
            )
            continue

        if kind == "criteria":
            raw_prio = clean_trimmed(row.get("Prioridade"), "Media")
            if raw_prio not in PRIORIDADE_OPCOES:
                errors.append(
                    f"Linha {line_num}: Prioridade '{raw_prio}' inválida (use {', '.join(PRIORIDADE_OPCOES)})."
                )
                continue

        # Determina ID final e ação (insert, update, skip)
        action = "insert"
        final_id = explicit_id
        if not final_id:
            final_id = compute_next_auto_id(prefix, known_ids)
            known_ids.append(final_id)
        elif final_id in existing_set:
            duplicate_ids.append(final_id)
            if duplicate_strategy == "skip":
                action = "skip"
                summary["skipped"] += 1
            elif duplicate_strategy == "overwrite":
                action = "update"
                summary["to_update"] += 1
            elif duplicate_strategy == "rename":
                final_id = compute_next_auto_id(prefix, known_ids)
                known_ids.append(final_id)
                action = "insert"
                summary["renamed"] += 1
                summary["to_insert"] += 1
        else:
            known_ids.append(final_id)

        if action == "insert" and (not explicit_id or explicit_id not in existing_set):
            summary["to_insert"] += 1

        if kind == "criteria":
            preview_row = {
                "ID": final_id,
                "Funcionalidade": clean_text(row.get("Funcionalidade"), ""),
                "Descricao": req_val,
                "Tipo": clean_text(row.get("Tipo"), "Funcional") or "Funcional",
                "Prioridade": raw_prio,
                "Responsavel": clean_text(row.get("Responsavel"), ""),
                "Status": raw_status,
            }
            db_payload = {
                "exec_id": exec_id,
                "crit_id": final_id,
                "funcionalidade": preview_row["Funcionalidade"],
                "descricao": preview_row["Descricao"],
                "tipo": preview_row["Tipo"],
                "prioridade": preview_row["Prioridade"],
                "responsavel": preview_row["Responsavel"],
                "status": preview_row["Status"],
            }
        else:
            preview_row = {
                "ID": final_id,
                "Funcionalidade": clean_text(row.get("Funcionalidade"), ""),
                "Titulo": req_val,
                "Passos": clean_text(row.get("Passos"), ""),
                "Esperado": clean_text(row.get("Esperado"), ""),
                "Status": raw_status,
                "Observacao": clean_text(row.get("Observacao"), ""),
            }
            db_payload = {
                "exec_id": exec_id,
                "test_id": final_id,
                "funcionalidade": preview_row["Funcionalidade"],
                "titulo": preview_row["Titulo"],
                "passos": preview_row["Passos"],
                "esperado": preview_row["Esperado"],
                "status": preview_row["Status"],
                "observacao": preview_row["Observacao"],
            }

        preview_row_with_action = {**preview_row, "Ação": "Ignorar (duplicado)" if action == "skip" else ("Atualizar" if action == "update" else "Inserir")}
        preview_rows.append(preview_row_with_action)
        if action == "insert":
            to_insert.append(db_payload)
        elif action == "update":
            to_update.append(db_payload)

    preview_df = pd.DataFrame(preview_rows) if preview_rows else pd.DataFrame(columns=[*ui_cols, "Ação"])
    return ImportResult(
        preview_df=preview_df,
        to_insert=to_insert,
        to_update=to_update,
        errors=errors,
        duplicate_ids=duplicate_ids,
        summary=summary,
    )
