# Evidências e Exportação de Relatório PDF

## Purpose

Permite anexar imagens de evidência aos casos de teste no Supabase Storage e consolidar os indicadores, critérios, casos de teste e evidências de um ciclo em um relatório PDF para download.

## Requirements

### Requirement: Upload e vínculo de evidências em nuvem
O sistema MUST exigir que `df_t` possua ao menos um caso de teste selecionado (`target` válido), sanitizar o nome do arquivo antes de montar o caminho `{exec_id}/{test_id}_{nome_sanitizado}` no bucket `"evidencias"`, definir `content-type` adequado e tratar erros tanto do Storage quanto da inserção na tabela `evidencias`.

#### Scenario: Upload e registro de imagem com sucesso
- **WHEN** o usuário seleciona um caso de teste válido, carrega uma imagem válida e clica em `"Vincular ao Caso de Teste"`
- **THEN** o arquivo sanitizado é enviado ao bucket `"evidencias"`, a URL pública é obtida, um registro é inserido em `evidencias` e `"Evidência salva no Storage!"` é exibido

#### Scenario: Tentativa de upload sem casos de teste no ciclo
- **WHEN** o ciclo não possui casos de teste cadastrados
- **THEN** o sistema desabilita ou bloqueia o vínculo de evidência com orientação clara e não envia arquivo com prefixo `None_`

#### Scenario: Falha no upload para o Storage ou gravação em tabela
- **WHEN** o Supabase Storage ou PostgREST retorna erro durante o envio da evidência
- **THEN** o sistema exibe mensagem de erro específica sem exibir confirmação falsa de sucesso

### Requirement: Exportação de gráficos do dashboard para imagem
Ao acionar `"Gerar Relatório PDF"`, o sistema MUST construir os gráficos `fig_pie` e `fig_bar` sob demanda com fundo branco e escala `2` via `kaleido` somente quando `df_t` não estiver vazio (evitando dependência implícita da aba Dashboard e `NameError` em ciclos vazios), garantindo remoção dos arquivos PNG temporários em bloco `finally`.

#### Scenario: Renderização estática dos gráficos para o relatório
- **WHEN** `df_t` possui casos de teste e o usuário clica em `"Gerar Relatório PDF"`
- **THEN** ambos os gráficos são construídos com fundo branco e exportados para PNG temporários via `kaleido`

#### Scenario: Geração de PDF em ciclo sem casos de teste
- **WHEN** o usuário clica em `"Gerar Relatório PDF"` em um ciclo com `df_t` vazio
- **THEN** o sistema gera o PDF sem gráficos de execução sem lançar `NameError`

#### Scenario: Limpeza garantida dos arquivos temporários dos gráficos
- **WHEN** a geração do PDF termina com sucesso ou falha durante `write_image` ou `gerar_pdf_completo`
- **THEN** todos os arquivos temporários criados em disco são removidos no bloco `finally`

### Requirement: Geração estruturada e download do relatório PDF
O sistema MUST construir o PDF via `QAReport` / `gerar_pdf_completo` recebendo as evidências como parâmetro (sem consulta direta ao banco), suportando UTF-8 completo no `fpdf2`, usando `multi_cell` em títulos longos, validando `response.raise_for_status()` e `Content-Type` no download de evidências (removendo `tmp_path` em `finally`) e invalidando `st.session_state["pdf_final"]` quando o ciclo ativo mudar.

#### Scenario: Geração completa com evidência acessível e indisponível
- **WHEN** `gerar_pdf_completo` processa um caso de teste com evidências vinculadas
- **THEN** imagens válidas baixadas com sucesso são inseridas no PDF e falhas no download ou renderização inserem o aviso textual `"[Evidência anexada, mas não pôde ser carregada no PDF]"`

#### Scenario: Download do relatório gerado
- **WHEN** `st.session_state["pdf_final"]` corresponde ao ciclo ativo
- **THEN** o botão `"Baixar PDF"` permite baixar os bytes do relatório com o nome `QA_{ciclo_ativo}.pdf`

#### Scenario: Texto com caracteres Unicode fora de Latin-1
- **WHEN** título, passos, descrição ou observações contêm travessão, aspas tipográficas ou emojis
- **THEN** o relatório PDF é gerado sem `FPDFUnicodeEncodingException`

#### Scenario: Troca de ciclo ativo após gerar PDF
- **WHEN** o usuário gera um PDF no Ciclo A e alterna o seletor para o Ciclo B
- **THEN** o estado em cache do PDF do Ciclo A é invalidado para impedir download de relatório de outro ciclo
