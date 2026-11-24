# ARTIFEX — Fase 01 em 24/11/2026

## Entrega

- A Home conversa em texto com o Codex App Server. Cinema, Imago e Sonus mantêm conversas e rascunhos próprios enquanto a aba está aberta. O painel exibe resposta incremental, conclusão, falha, cancelamento e recuperação do estado do pedido.
- Avançado começa recolhido. As preferências são enviadas como contexto do pedido. Proporção e estilo ficam disponíveis para imagem. Vídeo acrescenta duração desejada e áudio oferece duração e estilo. A seleção de arquivos de referência depende do registro de assets da Fase 02.
- A ponte tem ativação local por `-EnableCodex`. Ela verifica a sessão ChatGPT, usa conversas temporárias e aceita um pedido ativo por vez. A API valida a origem, o token do host, os identificadores e o corpo do pedido. Os códigos públicos preservam detalhes privados dos erros.
- Os três projetos DEMO têm miniaturas originais WebP produzidas localmente. A hierarquia, as cores e as proporções da interface foram conferidas com base na [referência visual](../design/previa_referencia.png).

## Verificação executada

| Execução | Resultado |
|---|---|
| `npm run typecheck`, `npm run lint`, `npm run build` | Passaram. O build incluiu as três miniaturas |
| `python -m pytest -q` com `ARTIFEX_HOME_TEST_PORT=5178`, `ARTIFEX_EXPECT_CODEX=1` | 31 testes passaram. 19 de API e 12 no Edge |
| `python -m ruff check services/api tests`, `python -m ruff format --check services/api tests` | Passaram |
| `python scripts/validar_blueprint.py` | 22 arquivos exigidos, 6 referências e 6 contratos verificados |
| `git diff --check` | Passou |
| `codex app-server generate-ts` e teste stdio com `codex-cli 0.171.0-alpha.13` | Protocolo local conferido. `initialize`, `account/read`, abertura e encerramento de conversa temporária confirmados. Nenhuma ferramenta MCP chamável nessa conversa |
| Edge → Vite → FastAPI → App Server simulado por stdio | Resposta parcial e final, cancelamento com `turn/interrupt`, queda e reconexão com rascunho preservado |
| POST de prova pela API e pelo proxy | API direta sem token e origem externa receberam 403. Corpo inválido com origem local pelo proxy recebeu 422 |
| `dev_stop.ps1`, `dev_start.ps1 -ApiPort 8016 -WebPort 5178 -EnableCodex` | API, frontend e App Server da sessão anterior encerrados. Nova sessão reportou `CODEX_SESSION_READY` e `ADAPTERS_NOT_CONFIGURED`. Contrato de pedido confirmado no OpenAPI |

A primeira sondagem de isolamento mostrou que um mapa MCP vazio preservava os servidores herdados. A ponte passou a desativar cada entrada no subprocesso e a verificar a configuração efetiva antes de abrir a conversa. O teste no Codex instalado verificou login e sessão temporária. Os pedidos com resposta e cancelamento usaram fixtures para preservar a cota da conta.

## Capturas

- Home da sessão local em [1440×900](fase_01_home_1440x900.png) e [390×844](fase_01_home_390x844.png). Também foi verificada em 1280×720.
- Conversa com resposta de teste em [1440×900](fase_01_conversa_1440x900.png) e [390×844](fase_01_conversa_390x844.png).

## Próxima fase

A [Fase 02](../prompts/FASE_02_DADOS_API.md) introduz projetos, episódios, cenas, takes e biblioteca persistentes. A Fase 03 conecta o MCP do ARTIFEX à fila e ao ComfyUI.
