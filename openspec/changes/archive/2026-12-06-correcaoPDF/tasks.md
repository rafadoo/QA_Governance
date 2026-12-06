# Tasks: Correção da Exportação de Gráficos no PDF e Resiliência (`correcaoPDF`)

> **Nota de governança (SDD):** Nenhuma tarefa abaixo deve ser executada em arquivos `.py` ou `requirements.txt` antes da revisão e aprovação explícita desta especificação pelo usuário.

## 1. Dependências e Compatibilidade de Ambiente

- [x] 1.1 Atualizar `requirements.txt` mantendo `kaleido==0.2.1` e fixando `plotly>=5.24.0,<6.0.0` (ex.: `plotly==5.24.1`), garantindo compatibilidade nativa com o binário embutido do Kaleido 0.2.1 sem exigir Chrome/Chromium externo no Streamlit Cloud; revisar se há outras dependências críticas que se beneficiam de faixa explícita (sem quebrar Python 3.13 no Streamlit Cloud).
- [x] 1.2 Reinstalar/sincronizar o ambiente local `./venv` exclusivamente via `./venv/bin/pip install -r requirements.txt -r requirements-dev.txt` e validar via `./venv/bin/python` que `fig.write_image(...)` / `fig.to_image(...)` gera PNG válido sem erros com `plotly < 6` e `kaleido==0.2.1`.
- [x] 1.3 Atualizar a documentação da stack em `README.md` e `openspec/config.yaml` refletindo a versão compatível do `plotly` com `kaleido==0.2.1`.

## 2. Organização de Código (Serviços vs. UI)

- [x] 2.1 Extrair a lógica de exportação estática de gráficos de `app/ui/tabs/export.py` (`_export_chart_images`) para `app/services/charts.py` (ex.: `export_execution_charts_png` retornando imagens em memória `bytes`/`io.BytesIO` ou via `@contextmanager` com limpeza automática), removendo gestão de `tempfile` e `os.unlink` da camada de UI.
- [x] 2.2 Ajustar `gerar_pdf_completo` em `app/services/pdf_report.py` para aceitar fluxos em memória (`bytes` / `io.BytesIO`) ou caminhos de arquivo nos parâmetros de gráficos (mantendo compatibilidade retroativa com chamadas existentes) e adicionar suporte opcional a indicação explícita quando os gráficos não puderem ser renderizados (`charts_unavailable: bool = False`).
- [x] 2.3 Simplificar `render_export_tab` em `app/ui/tabs/export.py` para apenas orquestrar chamada ao serviço de gráficos, busca de evidências e geração de PDF, mantendo o restante da UI e o controle de cache `st.session_state["pdf_final"]` intactos.

## 3. Tratamento de Erros, Observabilidade e Degradação Graciosa

- [x] 3.1 Definir exceção específica de domínio `ChartExportError` em `app/services/charts.py`, registrando no `logger` o motivo da falha juntamente com as versões carregadas de `plotly` e `kaleido` para facilitar diagnóstico em produção (Streamlit Cloud).
- [x] 3.2 Implementar degradação graciosa em `render_export_tab` (`app/ui/tabs/export.py`): ao capturar `ChartExportError`, registrar warning/exceção em log, exibir `st.warning(...)` amigável ao usuário informando que o PDF será gerado sem os gráficos e prosseguir normalmente com `gerar_pdf_completo` (sem gráficos), preservando acesso ao sumário tabular, critérios, casos de teste e evidências.
- [x] 3.3 Garantir que falhas de `RepositoryError` ou erros inesperados em `gerar_pdf_completo` continuem exibindo feedback adequado na UI sem expor stack traces brutos ao usuário final.

## 4. Testes Automatizados e Validação Final

- [x] 4.1 Adicionar teste real de exportação de gráficos em `tests/test_pdf_and_ui.py` usando `sample_testes_df` (não vazio), verificando assinatura PNG (`\x89PNG`) e geração completa do PDF (`%PDF-`) com os gráficos embutidos — garantindo que qualquer incompatibilidade `plotly`/`kaleido` falhe imediatamente no CI.
- [x] 4.2 Adicionar testes unitários e de UI (`AppTest`) em `tests/test_pdf_and_ui.py` simulando falha no motor Kaleido (`ChartExportError` / `RuntimeError`) para validar: (a) limpeza garantida de eventuais arquivos temporários, (b) exibição de `st.warning` na UI e (c) geração bem-sucedida do PDF em modo degradado sem gráficos.
- [x] 4.3 Executar toda a suíte de testes e compilação após a implementação (`./venv/bin/pytest -v` e `./venv/bin/python -m py_compile QaGovernance.py`), confirmando 100% de aprovação sem regressões no Dashboard ou na aba Exportar.
