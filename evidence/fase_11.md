# Fase 11 — Planejamento de câmera 3D

25/11/2026. A segunda implantação começa em **Projetos → Estrutura → selecione uma cena → Câmera 3D**. Ajuste abertura e encerramento e mova **Posição no plano** para conferir a transição. **Salvar plano de câmera** registra a alteração no histórico do projeto. [Abrir Projetos no ARTIFEX](https://artifex.pemaratech.com.br/#projetos)

## Escopo

O cenário esquemático tem uma grade de 1 m e uma marcação de sujeito de 1,75 m. A lente usa projeção de perspectiva com sensor horizontal de referência de 36 mm. A prévia acompanha a proporção do projeto, limitada a 1:3–4:1 para formatos extremos. A interpolação do ângulo horizontal usa o arco mais curto entre os dois enquadramentos.

O plano fica na cena, é incluído no ZIP portátil e pode ser consultado pelo Codex no projeto autorizado. O contrato reutiliza a revisão, o recibo idempotente e as regras de edição da cena. O cálculo da prévia acontece no navegador. O uso da trajetória física pelo gerador de vídeo depende de qualificação por motor. [Contrato de câmera](../contracts/camera-plan.schema.json)

## Verificações

- **120 testes da API** passaram com `python -m pytest -q services/api/tests`, `ARTIFEX_RUN_SONUS_UI=1` e dependências congeladas. A cobertura inclui limites de câmera, conflito de revisão, repetição da gravação, histórico, leitura via MCP e restauração de ZIP atual e antigo.
- **23 testes no Edge** passaram com `python scripts/test_web_windows.py --dist storage/fase_11/dist`. O Edge percorre abertura e encerramento, confere a prévia, salva, recarrega a cena e verifica o layout a 390 px.
- `npm --prefix apps/web run build`, Ruff nos arquivos Python alterados, `npm --prefix apps/web run lint`, `python scripts/validar_blueprint.py` e `python scripts/consolidar_documentacao.py --check`. O lint web sinalizou os dois avisos anteriores de Fast Refresh. O Pemara Quality Unify passou no código e no build.
- A migração SQLite 8 → 9 foi ensaiada em cópia consistente da base ativa. Preservou as cinco cenas existentes e passou nas checagens de integridade e chaves estrangeiras. O teste do gateway serviu o build com sessão de teste do Maestro e protegeu projeto e arquivos para visitante anônimo.

## Implantação web

- A API voltou a responder em 1,34 s e confirmou `cameraPlan` em uma cena existente. A fila permaneceu no worker registrado e as revisões das montagens conferiram com a cópia anterior à implantação.
- O login do ARTIFEX no domínio respondeu `200`. Sem sessão, o gateway retornou `401` em projetos e redirecionou ao login o pedido do bundle. A verificação autenticada usou uma sessão simulada do Maestro com o build publicado.
- O JavaScript publicado é `assets/index-CGarDfAR.js`, SHA-256 `6321beb82bcbdead8c5738ed3c74eed397e1a08a0d777a9c8386899ad4b0bc8a`. O índice anterior está em `storage/fase_11/index-before.html`, para reversão do frontend com a API atual. A cópia pré-migração permanece em `storage/fase_11/pre-migration.sqlite`.
