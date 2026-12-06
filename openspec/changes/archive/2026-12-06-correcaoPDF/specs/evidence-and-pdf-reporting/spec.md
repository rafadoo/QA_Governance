# Spec Delta — `evidence-and-pdf-reporting` (`correcaoPDF`)

## ADDED Requirements

### Requirement: Compatibilidade de dependências para renderização estática sem Chrome externo
O arquivo `requirements.txt` MUST manter `kaleido==0.2.1` (binário embutido sem dependência de Google Chrome/Chromium externo) pareado com uma faixa de versão compatível do `plotly` (`plotly>=5.24.0,<6.0.0`), evitando a instalação de `plotly>=6.0.0` que rejeita `kaleido<1.0.0` com `RuntimeError`.

#### Scenario: Exportação de gráficos em ambiente instalado a partir de requirements.txt
- **WHEN** as dependências são instaladas a partir de `requirements.txt` (em produção no Streamlit Cloud ou no `./venv` local) e `export_execution_chart_images` é chamado para um `df_testes` não vazio
- **THEN** a renderização via `kaleido==0.2.1` produz imagens PNG válidas sem exigir Chrome/Chromium externo e sem lançar `RuntimeError` de versão do Kaleido

### Requirement: Degradação graciosa quando a renderização estática dos gráficos falhar
Caso o motor de renderização de gráficos falhe em runtime (ex.: incompatibilidade de ambiente ou biblioteca de sistema ausente), o sistema MUST registrar o erro com detalhes de diagnóstico em log, notificar o usuário com aviso claro (`st.warning`) e ainda assim gerar o relatório PDF completo sem os gráficos de imagem, inserindo nota explicativa no Sumário Executivo.

#### Scenario: Falha no motor Kaleido durante geração do PDF
- **WHEN** o usuário aciona `"Gerar Relatório PDF"` com `df_testes` não vazio e o exportador de gráficos lança `ChartExportError` (ou `RuntimeError`)
- **THEN** o sistema registra o erro com versões instaladas de `plotly` e `kaleido`, exibe aviso na interface informando que os gráficos não puderam ser incluídos, limpa eventuais arquivos temporários e gera o PDF com sumário tabular, critérios, casos de teste, evidências e nota de indisponibilidade dos gráficos

## MODIFIED Requirements

### Requirement: Exportação de gráficos do dashboard para imagem
Ao acionar `"Gerar Relatório PDF"`, o sistema MUST delegar à camada de serviços (`app/services/charts.py`) a construção sob demanda dos gráficos `fig_pie` e `fig_bar` com fundo branco e escala `2` via `kaleido` somente quando `df_testes` não estiver vazio, garantindo gerenciamento seguro e limpeza determinística dos recursos temporários (via `@contextmanager` ou fluxo em memória `BytesIO`).

#### Scenario: Renderização estática dos gráficos para o relatório
- **WHEN** `df_testes` possui casos de teste e o usuário clica em `"Gerar Relatório PDF"`
- **THEN** ambos os gráficos são construídos com fundo branco pelo serviço de gráficos e exportados como PNG válidos via `kaleido` para inclusão no PDF

#### Scenario: Geração de PDF em ciclo sem casos de teste
- **WHEN** o usuário clica em `"Gerar Relatório PDF"` em um ciclo com `df_testes` vazio
- **THEN** o serviço não invoca o motor Kaleido e o sistema gera o PDF sem gráficos de execução sem lançar exceções

#### Scenario: Limpeza garantida dos arquivos temporários dos gráficos
- **WHEN** a geração do PDF termina com sucesso ou falha durante a renderização dos gráficos ou montagem em `gerar_pdf_completo`
- **THEN** todos os arquivos temporários criados em disco são removidos automaticamente antes do retorno da operação
