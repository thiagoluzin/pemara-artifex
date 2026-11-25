# Fase 06 — Codex e MCP

25/11/2026. O ARTIFEX está com a migração 008 ativa na [sessão principal](http://127.0.0.1:5180/).

## Entrega

- O host vincula cada conversa ao módulo e ao projeto. O MCP devolve cenas paginadas, takes, versões recentes e metadados das mídias autorizadas. As ferramentas verificam a autorização ativa e os IDs no domínio.
- **Continuação e edição → Propor plano ou revisão** salva um rascunho pendente para a cena ou o take escolhido pelo usuário. A seção funciona em projetos que ainda vão criar a montagem. O rascunho pode ser reaberto e tem registro de auditoria.
- Os recibos do SQLite permitem recuperar um job, uma edição ou um rascunho após a queda da ponte. Identificadores repetidos recuperam o resultado original. O texto da conversa fica em memória e a aba conserva apenas os identificadores necessários para consultar pedidos sem confirmação.
- A aprovação do host exige o valor booleano `true`. Uma proposta autoriza somente o rascunho, e uma edição continua vinculada ao clipe e à revisão esperada.

## Verificação

| Exercício | Resultado |
| --- | --- |
| App Server instalado | Sessão ChatGPT disponível. Uma conversa efêmera em modo somente leitura confirmou as 13 ferramentas do ARTIFEX. O teste de transporte terminou antes de enviar um turno. [Protocolo oficial](https://learn.chatgpt.com/docs/app-server) |
| Geração e recuperação em base isolada | O processo do Codex caiu depois de registrar uma geração. O worker concluiu o job de teste e a API reaberta devolveu o mesmo ID. O motor de teste registrou uma única submissão. |
| Montagem | Corte e retirada da abertura fixa criaram revisões. A revisão anterior ficou acessível, o FFmpeg exportou MP4 com áudio e a API reiniciada recuperou o resultado original. |
| Escopo e propostas | Propostas de plano e de revisão foram salvas como pendentes. O projeto vizinho ficou fora do contexto. Identificadores reapresentados, campos fora do contrato, aprovação inválida e revisão desatualizada seguiram as checagens do domínio. |
| API | 112 testes passaram na suíte padrão. O teste do Sonus que exige ativação explícita no Edge também passou, em execução separada com `ARTIFEX_RUN_SONUS_UI=1`. |
| Edge | 18 testes de Home, Projetos e Fase 06 passaram. A jornada nova cobriu a autorização, perda da resposta de envio, recarga da aba e reabertura do rascunho pelo projeto. |
| Sessão principal | A API reiniciou pelo console dedicado, iniciou com a migração 008 e voltou a abrir o projeto e a lista de rascunhos. Os processos dos workers conservaram a identidade. O job de Íris manteve o mesmo ID e permaneceu aguardando recursos. |

Comandos de verificação incluem `python -m pytest services/api/tests -q`, `python -m pytest tests/test_codex_phase06_ui.py tests/test_workspace_ui.py tests/test_home.py -q` com as portas da sessão de teste, `npm run typecheck`, `npm run lint`, `npm run build`, `python scripts/validar_blueprint.py` e `python scripts/consolidar_documentacao.py --check`.

O Ruff passou nos arquivos da fase. A verificação global ainda aponta dois imports no worker de geração e uma linha no teste de direção, todos anteriores à fase. O ESLint mantém dois avisos anteriores de atualização a quente.

O fluxo de pedidos completos foi exercitado com um App Server de teste. A ativação da fase reutiliza a sessão autenticada existente. O ensaio principal continua com o render de Íris aguardando recursos e com a revisão artística das produções a cargo do proprietário.

[Contrato Codex e MCP](../docs/09_CODEX_MCP.md) · [Escopo vigente da Fase 07](../prompts/FASE_07_WEB.md)
