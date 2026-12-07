# Evidências e Exportação de Relatório PDF

## Purpose

Permite anexar imagens de evidência aos casos de teste no Supabase Storage e consolidar os indicadores, critérios, casos de teste e evidências de um ciclo em um relatório PDF para download.

## Requirements

### Requirement: Upload e vínculo de evidências em nuvem
O sistema MUST exigir que `df_t` possua ao menos um caso de teste selecionado (`target` válido), validar antes do envio ao Supabase Storage que o arquivo é uma imagem íntegra em formato permitido (`PNG` ou `JPEG` verificado por assinatura binária/decodificação e MIME type compatível dentro do limite de tamanho configurado), sanitizar o nome do arquivo para `{exec_id}/{test_id}_{nome_sanitizado}` no bucket `"evidencias"` e tratar erros do Storage ou da tabela `evidencias`.

#### Scenario: Upload e registro de imagem com sucesso
- **WHEN** o usuário seleciona um caso de teste válido, carrega uma imagem PNG ou JPEG íntegra dentro do limite de tamanho e confirma o vínculo
- **THEN** o arquivo sanitizado é enviado ao bucket `"evidencias"`, a URL pública é obtida, um registro é inserido em `evidencias` e `"Evidência salva no Storage!"` é exibido

#### Scenario: Tentativa de upload de arquivo inválido, corrompido ou MIME incompatível
- **WHEN** o usuário envia um arquivo vazio, acima do limite permitido, com conteúdo não reconhecido como PNG/JPEG ou com MIME type incompatível (mesmo renomeado para `.png`/`.jpg`)
- **THEN** o sistema rejeita o arquivo com mensagem clara de validação antes de qualquer chamada ao Supabase Storage e sem gravar registro em `evidencias`

#### Scenario: Tentativa de upload sem casos de teste no ciclo
- **WHEN** o ciclo não possui casos de teste cadastrados
- **THEN** o sistema desabilita ou bloqueia o vínculo de evidência com orientação clara e não envia arquivo com prefixo `None_`

#### Scenario: Falha no upload para o Storage ou gravação em tabela
- **WHEN** o Supabase Storage ou PostgREST retorna erro durante o envio da evidência
- **THEN** o sistema exibe mensagem de erro específica sem exibir confirmação falsa de sucesso

### Requirement: Exportação de gráficos do dashboard para imagem
Ao acionar `"Gerar Relatório PDF"`, o sistema MUST construir sob demanda gráficos de execução com dados agregados, fundo branco, dimensões padronizadas e rótulos legíveis mesmo com nomes de módulos longos, exportando-os via `kaleido` em memória somente quando houver casos de teste e limpando determinísticamente quaisquer recursos temporários.

#### Scenario: Renderização estática dos gráficos para o relatório
- **WHEN** `df_testes` possui casos de teste e o usuário clica em `"Gerar Relatório PDF"`
- **THEN** ambos os gráficos são construídos com fundo branco pelo serviço de gráficos e exportados como PNG válidos via `kaleido` para inclusão no PDF

#### Scenario: Renderização estática de gráficos com módulos de nomes longos
- **WHEN** `df_testes` possui casos de teste com nomes de módulos longos e o usuário clica em `"Gerar Relatório PDF"`
- **THEN** os gráficos são construídos com fundo branco, agregação por módulo/status e margens ajustadas evitando corte de rótulos na imagem PNG exportada

#### Scenario: Geração de PDF em ciclo sem casos de teste
- **WHEN** o usuário clica em `"Gerar Relatório PDF"` em um ciclo sem casos de teste
- **THEN** o serviço não invoca o motor Kaleido e o sistema gera o PDF sem gráficos de execução sem lançar exceções

#### Scenario: Limpeza garantida dos arquivos temporários dos gráficos
- **WHEN** a geração do PDF termina com sucesso ou falha durante a renderização dos gráficos ou montagem em `gerar_pdf_completo`
- **THEN** todos os arquivos temporários criados em disco são removidos automaticamente antes do retorno da operação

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

### Requirement: Geração estruturada e download do relatório PDF
O sistema MUST gerar o PDF completo sem consulta direta ao banco, suportando UTF-8 completo, layout dinâmico na capa sem colisão com títulos longos, cabeçalho e rodapé com paginação (`Página X de Y`), sumário executivo com indicadores de estado atual, critérios sem truncamento, defeitos, casos com vínculos e download com nome de arquivo sanitizado (`QA_{slug}.pdf`).

#### Scenario: Geração completa com evidência acessível e indisponível
- **WHEN** `gerar_pdf_completo` processa um caso de teste com evidências vinculadas
- **THEN** imagens válidas baixadas com sucesso são inseridas proporcionalmente no PDF e falhas no download ou renderização inserem aviso textual multi-linha legível `"[Evidência anexada, mas não pôde ser carregada no PDF]"`

#### Scenario: Título de projeto e textos muito longos no relatório PDF
- **WHEN** o título do projeto/ciclo, descrições de critérios, títulos/passos de testes ou observações contêm textos extensos ou tokens contínuos longos sem espaços
- **THEN** o PDF quebra linhas automaticamente dentro das margens úteis sem sobreposição na capa, sem invasão de colunas e sem truncamento silencioso de descrições

#### Scenario: Download do relatório gerado
- **WHEN** `st.session_state["pdf_final"]` corresponde ao ciclo ativo
- **THEN** o botão `"Baixar PDF"` permite baixar os bytes do relatório no formato `QA_{slug}.pdf`

#### Scenario: Download com nome de ciclo contendo caracteres especiais ou extensão longa
- **WHEN** `st.session_state["pdf_final"]` corresponde ao ciclo ativo cujo título possui barras, acentos especiais, emojis ou grande extensão
- **THEN** o botão `"Baixar PDF"` disponibiliza os bytes do relatório com nome sanitizado e comprimento limitado no formato `QA_{slug}.pdf`

#### Scenario: Texto com caracteres Unicode fora de Latin-1
- **WHEN** título, passos, descrição ou observações contêm travessão, aspas tipográficas ou emojis
- **THEN** o relatório PDF é gerado sem `FPDFUnicodeEncodingException`

#### Scenario: Troca de ciclo ativo após gerar PDF
- **WHEN** o usuário gera um PDF no Ciclo A e alterna o seletor para o Ciclo B
- **THEN** o estado em cache do PDF do Ciclo A é invalidado para impedir download de relatório de outro ciclo

### Requirement: Aba dedicada de consulta e visualização ampliada de evidências
O sistema MUST disponibilizar uma aba dedicada `"Evidências"` para consultar anexos do ciclo ativo com filtros por caso de teste (`test_id`) e status de execução do caso, preservar o contexto selecionado via Execução Rápida sem sobrescrever filtros manuais quando não houver contexto pendente, atualizar a listagem imediatamente após novos uploads, exibir visualização ampliada segura com download sem prefixo duplicado e tratar de forma resiliente anexos antigos inválidos ou inacessíveis.

#### Scenario: Consulta contextual preservando ciclo e caso vindos da Execução Rápida
- **WHEN** o usuário navega a partir da Execução Rápida de `CT-002` no ciclo ativo para a aba `"Evidências"`
- **THEN** a aba `"Evidências"` inicializa filtrada pelo `exec_id` ativo e com o caso `CT-002` pré-selecionado, exibindo seus anexos em visualização ampliada e opção de acesso/download seguro

#### Scenario: Filtro por caso de teste e status na aba Evidências
- **WHEN** o usuário altera os filtros de caso de teste ou status de execução na aba `"Evidências"`
- **THEN** a listagem exibe somente as evidências pertencentes aos casos que atendem aos filtros selecionados, atualizando a contagem exibida, sem ser sobrescrita por navegações normais entre abas

#### Scenario: Atualização imediata e nome limpo no download na aba Evidências
- **WHEN** o usuário envia uma nova evidência na aba `"Evidências"` cujo arquivo já possui prefixo `CT-002_`
- **THEN** a aba recarrega exibindo o novo anexo na listagem e disponibiliza o botão de download sem duplicar o prefixo `CT-002_` no nome do arquivo

#### Scenario: Tratamento resiliente de evidência antiga inválida ou indisponível
- **WHEN** a aba `"Evidências"` carrega um anexo legado cujo download falha, cujo MIME type não é `image/png`/`image/jpeg` ou cuja decodificação via Pillow falha
- **THEN** o sistema exibe aviso claro indicando que o arquivo legado está corrompido, incompatível ou indisponível sem quebrar a renderização dos demais anexos nem a aplicação

### Requirement: Invalidação de cache do PDF ao alterar vínculos ou evidências
O sistema MUST invalidar o cache em sessão do relatório PDF do ciclo ativo sempre que vínculos entre critérios e casos de teste, critérios, casos de teste (incluindo criação rápida/vazia e clonagem para o ciclo ativo) ou registros de evidências forem modificados no ciclo.

#### Scenario: Invalidação após alteração de vínculos N:N
- **WHEN** o usuário associa ou remove vínculos entre critérios e casos de teste no ciclo ativo após já ter gerado um PDF em sessão
- **THEN** o cache em sessão do PDF do ciclo ativo é limpo para evitar download de relatório desatualizado

#### Scenario: Invalidação após novo upload ou alteração de evidências
- **WHEN** uma nova evidência é vinculada ao ciclo ativo por qualquer aba com upload habilitado
- **THEN** o cache em sessão do PDF do ciclo ativo é invalidado automaticamente

#### Scenario: Invalidação após criação ou clonagem de critérios e casos no ciclo ativo
- **WHEN** o usuário cria um critério ou caso de teste (vazio ou via template rápido) ou clona casos de teste tendo o ciclo ativo como destino
- **THEN** o cache em sessão do PDF do ciclo ativo é invalidado automaticamente

### Requirement: Legibilidade tabular e quebra automática em critérios e casos no PDF
O sistema MUST renderizar as tabelas de resumo executivo e critérios de aceite com células multi-linha de altura dinâmica e repetição de cabeçalho entre páginas, exibindo integralmente `ID`, `Funcionalidade`, `Descrição`, `Prioridade`, `Status`, `Casos Vinculados` e `Status de Cobertura`, além de separar `MÓDULO` e `STATUS` no detalhamento dos casos sem sobreposição horizontal.

#### Scenario: Critérios com descrições extensas e quebra de página
- **WHEN** existem critérios de aceite com descrições superiores a 200 caracteres distribuídos em múltiplas páginas do PDF
- **THEN** cada linha ajusta sua altura ao conteúdo completo sem reticências artificiais, e o cabeçalho da tabela é repetido no topo da página seguinte

#### Scenario: Detalhamento de caso com nome de módulo extenso
- **WHEN** um caso de teste possui nome de módulo longo (superior a 40 caracteres)
- **THEN** os campos `MÓDULO` e `STATUS` são renderizados com quebra de linha adequada sem sobreposição de texto entre colunas

### Requirement: Inclusão de defeitos e dimensionamento seguro de gráficos e evidências no PDF
O sistema MUST incluir no PDF uma seção dedicada de indicadores e listagem de defeitos (`df_bugs`) quando houver bugs registrados no ciclo, além de verificar o espaço vertical restante antes de inserir gráficos e dimensionar imagens de evidência respeitando largura e altura máximas proporcionais acompanhadas de legenda (`arquivo` e `data`).

#### Scenario: Ciclo com defeitos registrados exportado para PDF
- **WHEN** o ciclo ativo possui bugs registrados e o usuário gera o relatório PDF
- **THEN** o documento apresenta a contagem resumida de defeitos e a listagem legível com título, módulo, prioridade, ambiente, status, ID externo/integração e descrição

#### Scenario: Imagem de evidência em formato retrato alto ou em final de página
- **WHEN** uma evidência anexada possui altura proporcional elevada ou o cursor vertical está próximo ao fim da página
- **THEN** o gerador insere quebra de página quando necessário e escala a imagem mantendo a proporção para caber dentro da área útil da página junto com sua legenda
