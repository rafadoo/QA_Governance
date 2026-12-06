# Proposal: Correção da Exportação de Gráficos no PDF e Resiliência em Produção (`correcaoPDF`)

## Why

Em produção (Streamlit Cloud, Python 3.13), a geração de relatório PDF na aba **Exportar** (`app/ui/tabs/export.py`, linha 91 -> `_export_chart_images`, linha 38) falha com:

```text
RuntimeError: Image export requires the Kaleido package, v1.0.0 or greater,
which can be installed using pip:
    $ pip install --upgrade "kaleido>=1"
```

### Causa Raiz Identificada

1. **Incompatibilidade de versões entre `plotly` (sem pinagem) e `kaleido==0.2.1`:**
   - Embora [requirements.txt](../../../requirements.txt) já fixe `kaleido==0.2.1` (versão com executável embutido que não requer Chrome/Chromium externo), a dependência `plotly` está declarada sem restrição de versão (`plotly`).
   - Em produção (Streamlit Cloud) e no próprio ambiente local `./venv` (`plotly 7.2.0` + `kaleido 0.2.1`), o `pip` instala `plotly >= 6.0.0`.
   - A partir do **Plotly 6.0.0**, a função `plotly.io._kaleido.kaleido_available()` rejeita explicitamente qualquer `kaleido < 1.0.0` e lança `RuntimeError` em `fig.write_image(...)`, mesmo quando `kaleido==0.2.1` está instalado e funcional.
2. **Lacuna na suíte de testes:**
   - Em [tests/test_pdf_and_ui.py](../../../tests/test_pdf_and_ui.py), `test_export_tab_empty_tests_and_pdf_cache_invalidation` exercita `_export_chart_images(pd.DataFrame())` apenas para o caso vazio (que retorna `(None, None)` antes de chamar `write_image`). A renderização estática real com `DataFrame` não vazio nunca foi coberta por teste, permitindo que `plotly==7.2.0` + `kaleido==0.2.1` passassem nos 38 testes mesmo quebrados em runtime.
3. **Acoplamento de infraestrutura na UI e ausência de degradação graciosa:**
   - A lógica de renderização estática, criação e limpeza de arquivos temporários (`_export_chart_images`, `tempfile`, `os.unlink`) reside na camada de interface ([app/ui/tabs/export.py](../../../app/ui/tabs/export.py)) em vez de residir na camada de serviços ([app/services/charts.py](../../../app/services/charts.py)).
   - Quando a exportação dos gráficos falha (por incompatibilidade de versão ou ausência de biblioteca de sistema no container PaaS), toda a geração do PDF é abortada com mensagem genérica, impedindo o usuário de baixar o relatório com sumário, critérios, casos de teste e evidências.

## What Changes

- **Alinhamento e pinagem de dependências compatíveis (`requirements.txt`):**
  - Manter `kaleido==0.2.1` (binário embutido, sem Chrome/Chromium externo) e restringir `plotly` para a faixa compatível `plotly>=5.24.0,<6.0.0` (ex.: `plotly==5.24.1`), garantindo compatibilidade direta entre `fig.write_image` / `fig.to_image` e `kaleido==0.2.1` tanto em Python 3.12 (`./venv`) quanto em Python 3.13 (Streamlit Cloud).
  - Avaliar e documentar a pinagem das demais dependências de runtime ou verificação de compatibilidade no deploy (Streamlit Cloud) e atualizar documentação de stack em [openspec/config.yaml](../../config.yaml) e [README.md](../../../README.md).
- **Organização de código e separação de responsabilidades:**
  - Mover a exportação estática de gráficos da camada de UI ([app/ui/tabs/export.py](../../../app/ui/tabs/export.py)) para o serviço de gráficos ([app/services/charts.py](../../../app/services/charts.py)), encapsulando geração de imagens e gestão segura de recursos (via `@contextmanager` de temporários ou exportação direta em `BytesIO` para o `fpdf2`), eliminando duplicação de limpeza `try/except/finally` entre `_export_chart_images` e `render_export_tab`.
  - Reduzir `render_export_tab` à orquestração de estado Streamlit, chamadas de serviço/repositório e exibição de feedback ao usuário.
- **Tratamento de erro, observabilidade e degradação graciosa:**
  - Introduzir exceção específica de serviço (ex.: `ChartExportError`) para falhas na renderização estática dos gráficos e registrar log estruturado com diagnóstico de versão (`plotly` e `kaleido`).
  - Implementar **degradação graciosa** no fluxo de exportação: se a renderização das imagens dos gráficos falhar no ambiente de execução, emitir `st.warning(...)` claro e prosseguir com a geração do PDF sem os gráficos (incluindo nota explicativa no Sumário Executivo em [app/services/pdf_report.py](../../../app/services/pdf_report.py)), preservando a entrega do relatório completo ao usuário.
- **Cobertura de testes automatizados:**
  - Adicionar teste de integração real para exportação de gráficos com `sample_testes_df` não vazio em [tests/test_pdf_and_ui.py](../../../tests/test_pdf_and_ui.py), validando geração de PNGs válidos e incorporação no PDF (detectando imediatamente qualquer incompatibilidade `plotly`/`kaleido` via `./venv/bin/pytest`).
  - Adicionar testes unitários e `AppTest` simulando falha do motor de exportação (`RuntimeError` / `ChartExportError`) para validar limpeza de recursos temporários, logging e degradação graciosa do PDF na aba Exportar.

## Capabilities

### New Capabilities

- Nenhuma nova capacidade de produto; o escopo concentra-se em correção de compatibilidade de runtime, organização modular e resiliência da exportação de PDF.

### Modified Capabilities

- `evidence-and-pdf-reporting`: Fixação da matriz compatível `plotly < 6` + `kaleido==0.2.1`, extração da exportação estática de gráficos para a camada de serviços, tratamento de erro com diagnóstico e degradação graciosa do PDF quando a renderização de gráficos falhar, além de testes reais com `df_testes` não vazio.

## Impact

- **Dependências:** [requirements.txt](../../../requirements.txt) (restrição de versão do `plotly` compatível com `kaleido==0.2.1`) e atualização do ambiente local `./venv` via `./venv/bin/pip`.
- **Módulos Python afetados (após aprovação):**
  - [app/services/charts.py](../../../app/services/charts.py)
  - [app/services/pdf_report.py](../../../app/services/pdf_report.py)
  - [app/ui/tabs/export.py](../../../app/ui/tabs/export.py)
- **Testes e Documentação:** [tests/test_pdf_and_ui.py](../../../tests/test_pdf_and_ui.py), [README.md](../../../README.md) e [openspec/config.yaml](../../config.yaml).
- **Restrição SDD:** Nenhum arquivo `.py` ou `requirements.txt` será alterado antes da aprovação explícita desta especificação pelo usuário.
