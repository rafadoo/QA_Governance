# Design: Correção da Exportação de Gráficos no PDF e Resiliência (`correcaoPDF`)

## Context

O traceback ocorrido em produção (Streamlit Cloud, Python 3.13) evidencia exatamente a origem da falha:

1. Em [app/ui/tabs/export.py](../../../app/ui/tabs/export.py#L38), `_export_chart_images` chama `fig_pie.write_image(pie_path, scale=2)`.
2. No ambiente instalado, [requirements.txt](../../../requirements.txt) fixa `kaleido==0.2.1`, porém declara `plotly` sem versão máxima. Isso levou à instalação de `plotly>=6.0.0` (inclusive `plotly==7.2.0` no `./venv` local).
3. Em `plotly/io/_kaleido.py`, o Plotly v6+/v7+ verifica `Version(importlib_metadata.version("kaleido")) >= Version("1.0.0")`, lançando `RuntimeError` mesmo com `kaleido==0.2.1` presente no ambiente (validado localmente no `./venv`, onde `PlotlyScope().transform(...)` direto do `kaleido==0.2.1` gera PNG válido normalmente, enquanto `fig.write_image(...)` pelo `plotly==7.2.0` falha imediatamente).
4. Além disso, `tests/test_pdf_and_ui.py` testava `_export_chart_images` apenas com `pd.DataFrame()` vazio, mascarando a quebra em `write_image`.

## Goals / Non-Goals

**Goals:**
- Restaurar a exportação estática de gráficos Plotly no PDF usando `kaleido==0.2.1` (binário embutido, sem dependência de Chrome/Chromium externo no Streamlit Cloud).
- Desacoplar a exportação de imagens da camada de UI (`app/ui/tabs/export.py`) para a camada de serviços (`app/services/charts.py`).
- Garantir que falhas pontuais de renderização de imagem dos gráficos não bloqueiem a entrega do relatório PDF completo ao usuário.
- Cobrir a exportação real de gráficos (com dados não vazios) e cenários de falha na suíte `pytest`.

**Non-Goals:**
- Migrar para `kaleido >= 1.0.0` com instalação de Chromium via `packages.txt` no Streamlit Cloud (explicitamente descartado pelo requisito de manter `kaleido==0.2.1`).
- Substituir Plotly por outra biblioteca de gráficos (ex.: Matplotlib) neste momento.

## Decisions

### 1. Pinagem compatível `plotly>=5.24.0,<6.0.0` + `kaleido==0.2.1`
- **Decisão:** Manter `kaleido==0.2.1` em `requirements.txt` e restringir `plotly>=5.24.0,<6.0.0` (ex.: `plotly==5.24.1`), mantendo `fig.write_image` / `fig.to_image` suportados nativamente sem depender de Chrome externo.
- **Alternativas consideradas:**
  - *Chamar `kaleido.scopes.plotly.PlotlyScope` diretamente contornando `plotly.io`:* Evitaria downgrade do `plotly`, mas depende de API interna do `kaleido` 0.2.1 sem garantia de contrato com figuras serializadas de `plotly 7.x` (templates/propriedades novas podem quebrar o bundle JS do Kaleido 0.2.1).
  - *Atualizar para `kaleido>=1.0.0` + `chromium` em `packages.txt`:* Rejeitada por aumentar peso do container, tempo de cold-start e fragilidade com binários externos no Streamlit Cloud.
- **Compatibilidade verificada a validar após aprovação:** Checar no `./venv` se `plotly==5.24.1` funciona perfeitamente com `streamlit==1.68.0`, `pandas==3.1.2` e Python 3.12/3.13.

### 2. Extração da exportação estática para `app/services/charts.py`
- **Decisão:** Mover `_export_chart_images` da UI para `app/services/charts.py` (ex.: `export_execution_chart_images(df_testes)` usando `@contextmanager` para caminhos temporários ou retornando `tuple[bytes | None, bytes | None]` / `io.BytesIO` aceito diretamente por `fpdf2.FPDF.image()`).
- **Benefício:** Usar `io.BytesIO` (ou `@contextmanager`) elimina a criação manual de múltiplos `NamedTemporaryFile(delete=False)` e a lógica duplicada de `os.unlink` espalhada entre `_export_chart_images` e `render_export_tab`.
- **Compatibilidade retroativa:** Manter assinatura de `gerar_pdf_completo` compatível aceitando `str | BytesIO | None` (ou manter caminhos gerenciados por `@contextmanager` caso testes externos passem caminhos).

### 3. Tratamento de erro e degradação graciosa
- **Decisão:**
  - Criar `ChartExportError(RuntimeError)` em `app/services/charts.py` encapsulando falhas de `write_image` / `to_image` e registrando no `logger` as versões efetivas de `plotly` e `kaleido` para diagnóstico rápido em produção.
  - Em `render_export_tab` (`app/ui/tabs/export.py`), capturar `ChartExportError`: registrar `logger.warning`/`logger.exception`, exibir `st.warning("Não foi possível gerar as imagens dos gráficos; o relatório PDF será gerado sem os gráficos.")` e invocar `gerar_pdf_completo(..., img_pie_path=None, img_bar_path=None, charts_unavailable=True)`.
  - Em `gerar_pdf_completo` (`app/services/pdf_report.py`), quando `charts_unavailable=True`, imprimir nota discreta no Sumário Executivo explicando a omissão dos gráficos.

## Risks / Trade-offs

- **[Downgrade de `plotly` 7.x -> 5.24.x com `pandas 3.x` / `streamlit 1.68`]** → Validar toda a suíte `./venv/bin/pytest` (incluindo `AppTest` do Dashboard e Exportar) e verificar renderização dos gráficos após instalar `plotly>=5.24.0,<6.0.0` no `./venv`.
- **[Dependências de sistema do binário `kaleido==0.2.1` em containers Linux mínimos]** → O executável `kaleido 0.2.1` já embute o Chromium/Skia; caso o container base do Streamlit Cloud falhe ao executar o binário por alguma lib SO específica, a degradação graciosa garante que o PDF continue sendo gerado sem travar a operação do time de QA, e o log registrará o erro exato para eventual ajuste pontual em `packages.txt`.
