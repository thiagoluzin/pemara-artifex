# ARTIFEX — Fase 00 concluída em 24/11/2026

O Codex assumiu a implementação a partir do [prompt mestre original](../ARTIFEX_PROMPT_MESTRE_INKLING_2.txt). O checkpoint `54a0750` registra a base recebida. A implementação validada está em `6daacc4` e a revisão de produto está em `c7285ed`. As versões do ambiente e as consultas estão no [preflight](preflight.md).

## Entrega

- A Home React/TypeScript abre em modo simples com um campo de pedido ao Codex. Cinema, Imago e Sonus mudam o contexto e preservam seus rascunhos em memória durante a sessão. Avançado começa recolhido. A navegação funciona por teclado e a busca filtra os projetos DEMO.
- A API FastAPI expõe `/v1/health` e `/v1/capabilities`. O painel lê a disponibilidade via proxy local e oferece nova tentativa se a consulta falhar. O estado atual mantém o envio desabilitado.
- Os scripts de desenvolvimento aceitam portas configuráveis, verificam o serviço antes de anunciar prontidão e encerram processos identificados pelo PID e pelo horário de início registrados na sessão.
- O requisito de receber pedidos em linguagem natural pelo Codex foi registrado em `AGENTS.md` e `docs/09_CODEX_MCP.md`. Para esta entrega, “ConfiWire” foi interpretado como ComfyUI. A aba Continuação e edição foi especificada com contexto de projeto, timeline, seleção e revisões recuperáveis.

## Verificação executada

| Execução | Resultado |
|---|---|
| `npm run lint`, `npm run typecheck`, `npm run build` | Passaram |
| `npm test` | 10 testes de API passaram, incluindo CORS, saúde e capacidades |
| `$env:ARTIFEX_HOME_TEST_PORT='5178'; npm run test:home` | 7 testes no Edge passaram |
| `python -m pytest -q` com `ARTIFEX_HOME_TEST_PORT=5178` | 17 testes passaram na execução final |
| `python -m ruff check services/api tests` e `python -m ruff format --check services/api tests` | Passaram |
| `python scripts/validar_blueprint.py` | 22 arquivos exigidos, 6 referências e 6 contratos verificados |
| `git diff --check` | Passou nas alterações registradas |
| `scripts/dev_start.ps1 -ApiPort 8016 -WebPort 5178` e `scripts/dev_stop.ps1` | Conflito de porta e sessão duplicada recusados. A parada encerrou os dois PIDs registrados. Os três listeners preexistentes permaneceram ativos. A sessão foi iniciada novamente. |
| `codex app-server --listen stdio://` | O processo local respondeu a `initialize` no teste isolado de protocolo |

A primeira execução dos scripts encontrou mais de um caminho para `python`; a seleção do executável foi corrigida e o start/stop foi revalidado. O primeiro teste de `Ctrl+K` evidenciou uma corrida com o carregamento da Home. O registro do atalho passou a ocorrer durante a montagem da interface e o teste foi repetido com a tela montada.

O navegador foi verificado em 1440×900, 1280×720 e 390×844 sem rolagem horizontal. Os casos incluíram digitação e troca de contexto, foco por teclado, navegação móvel, consulta à API, erro e nova tentativa. Capturas com a API ativa em [1440×900](fase_00_home_1440x900.png) e [390×844](fase_00_home_390x844.png).

## Próxima fase

[Fase 01 — Pedidos em linguagem natural](../prompts/FASE_01_HOME.md) integra o envio real e a resposta do Codex. A Fase 03 conecta o MCP e a geração qualificada no ComfyUI. A Fase 04 aplica edições conversacionais em revisões de montagem. A inspeção visual atual cobriu a disposição da interface e a legibilidade nos tamanhos testados.
