## MODIFIED Requirements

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

## ADDED Requirements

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
