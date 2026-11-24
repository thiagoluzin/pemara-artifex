# ARTIFEX — Fase 03 em 24/11/2026

## Entrega

- **Imago** recebe o pedido em texto via Codex App Server. A opção **Autorizar uma imagem local** vincula a autorização ao turno, ao projeto escolhido e ao perfil H3 Image.
- O MCP do ARTIFEX entrega a solicitação à API, que aplica a autorização e registra um único job por pedido. O worker independente aguarda disponibilidade de fila e memória, acompanha o prompt pelo mesmo identificador e registra o PNG validado na Biblioteca. A conversa e **Projetos → Gerações** exibem o estado e o recibo da API.
- **Modelos** mostra o perfil `h3_image_2560_v1` de 2560 × 1440 nativos e os motivos de indisponibilidade do runtime. O indexador lê metadados safetensors da pasta de LoRAs dedicada e calcula SHA-256. O perfil oferece um único motor qualificado para seleção Auto ou manual e veda referências e LoRAs.
- A execução usa ComfyUI 0.45.0 em `127.0.0.1:8196`, no runtime dedicado do ARTIFEX. A instância do Maestro usa `127.0.0.1:8188`.

## Verificação executada

| Execução | Resultado |
|---|---|
| `python -m pytest -q --tb=short` com Home em `5178` | 55 testes passaram. A jornada de Projetos e Biblioteca foi executada à parte, em raiz isolada, e passou. |
| `services/api/tests/test_generation.py` | O App Server simulado acionou o MCP stdio e a API. O FakeComfyServer comprovou admissão, pausa por memória e fila, cancelamento, reconciliação sem reenvio, rejeição de saída fora da pasta do job, PNG e recibo. A imagem da fixture ficou na raiz de testes. |
| `npm run lint` e `npm run build` | Passaram, incluindo a checagem TypeScript do build. |
| `python -m ruff check`, `python -m ruff format --check` e `git diff --check` | Passaram no escopo da fase. |
| `python scripts/validar_blueprint.py` e `Draft202012Validator` | Blueprint, esquemas JSON e manifesto H3 retornado pela API verificados. |
| MCP dedicado, `server_info`, `system_stats` e `validate_workflow` | Endpoint e versão conferidos. Grafo de sete nós válido, sem avisos, nós de parceiro ou créditos. O MCP do runtime traz uma lista histórica, por isso o worker consulta `/queue` para admissão. |
| `Get-FileHash -Algorithm SHA256` | Os três pesos instalados coincidiram com os hashes da bancada H3 local. |
| Codex App Server instalado, `mcpServerStatus/list` e `mcpServer/tool/call` | Somente as cinco ferramentas do ARTIFEX ficaram acessíveis no subprocesso. A chamada de criação sem autorização ativa alcançou a API e recebeu `GENERATION_APPROVAL_REQUIRED`. |

| Arquivo usado no perfil | SHA-256 |
|---|---|
| `minimax_h3_image_pruned_w4a8.safetensors` | `517cc19b85348386f4df7c806dce80d839d0899e7cdaa3e1dbb09de964381dbb` |
| `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | `35a88d51044231fe332301d7a62aa81e3f2cba62febeb446e2c1e3e0ef76f2c6` |
| `minimax_h3_image_vae_fp16.safetensors` | `d80e9c2e5cfc9844869961ff5a58c9a9e52182df6bfb30b26018dd7f348721af` |

## Aceite com GPU

O primeiro pedido real chegou ao Codex. A política do App Server bloqueou a ferramenta de escrita antes da criação do job. A Biblioteca do projeto de validação permaneceu sem uma geração. A correção aplicou a aprovação de ferramentas somente ao MCP do ARTIFEX, com lista de cinco ferramentas e verificação da autorização do turno na API. A correção passou na chamada local do App Server instalado. O teste com uma nova conversa real aguarda autorização para um segundo envio à conta Codex.

Na bancada anterior, uma imagem H3 de 2560 × 1440 atingiu cerca de 29–30 GiB de VRAM total da GPU. Nesta fase, a primeira tentativa da conversa atingiu 2.730 MiB nos 32 pontos amostrados, sem atividade de render associada. Os limites de admissão do perfil são 28 GiB de VRAM livre e 32 GiB de RAM disponível.

## Operação e limites

A [Home do ARTIFEX](http://127.0.0.1:5178/) usa a API em `8016` e a raiz `storage/data`. O proxy de desenvolvimento usa um token em memória e valida o contexto da requisição na API. Um processo local com acesso ao proxy consegue reproduzir os cabeçalhos do navegador. A rota interna MCP tem token próprio e fica fora desse proxy. A proteção pelo canal nativo está prevista no empacotamento.

Na [captura de Imago](fase_03_imago_preflight_1440x900.png), o perfil local está disponível e o envio aguarda a seleção do projeto e o texto do pedido.

Os checkpoints da implementação são `9d966c5` para o domínio e a integração e `1d759a6` para a interface.
