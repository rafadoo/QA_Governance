# Regras do Projeto QA Goverance

## Ambiente Python (venv)
- Sempre execute scripts, testes e instalações de pacotes utilizando o ambiente virtual local localizado em `./venv/bin/python` e `./venv/bin/pip`.
- Nunca instale dependências no Python global do sistema.

## Fluxo Spec-Driven Development (SDD)
- Nunca implemente novas funcionalidades diretamente nos arquivos `.py` sem uma especificação aprovada em `openspec/changes/`.
- Ao receber um pedido de nova feature ou alteração estrutural, siga estritamente esta ordem:
  1. Gere a proposta e os requisitos (`proposal.md`, `spec.md` e `tasks.md`) dentro de `openspec/changes/<nome-da-feature>/`.
  2. Pare e aguarde minha aprovação explícita da especificação.
  3. Somente após aprovação, implemente o código seguindo o `tasks.md` e valide os resultados com `./venv/bin/pytest`.
