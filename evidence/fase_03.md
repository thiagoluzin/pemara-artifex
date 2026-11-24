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
| `python -X utf8 storage/dev/fase_03_real_smoke.py --repeat-authorized-turn` | O único pedido autorizado para o novo teste criou um job real. O Edge mostrou o PNG e o recibo. Ao reabrir a Biblioteca, a prévia decodificou em 2560 × 1440. |

| Arquivo usado no perfil | SHA-256 |
|---|---|
| `minimax_h3_image_pruned_w4a8.safetensors` | `517cc19b85348386f4df7c806dce80d839d0899e7cdaa3e1dbb09de964381dbb` |
| `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | `35a88d51044231fe332301d7a62aa81e3f2cba62febeb446e2c1e3e0ef76f2c6` |
| `minimax_h3_image_vae_fp16.safetensors` | `d80e9c2e5cfc9844869961ff5a58c9a9e52182df6bfb30b26018dd7f348721af` |

## Aceite com GPU

O primeiro pedido real chegou ao Codex. A política do App Server bloqueou a ferramenta antes da criação do job. A correção aplicou aprovação de ferramentas somente ao MCP do ARTIFEX, com lista de cinco ferramentas e verificação da autorização do turno na API.

Às 10h43 de 24/11/2026, horário de Brasília, o novo pedido autorizado criou o job `6dc0c94b-fd79-49b8-80f9-5bca7c2d358a` para uma fotografia de uma xícara azul-cobalto. A API registrou o fluxo de `QUEUED` até `COMPLETED`, e o MCP dedicado confirmou `completed` para o mesmo prompt. O projeto de teste tem um único job, com um PNG de **2560 × 1440** e 5.375.922 bytes. A cópia da Biblioteca e a prévia HTTP coincidiram byte a byte. O workflow gravado dentro do PNG corresponde ao SHA-256 do recibo. A revisão artística permanece pendente. [Recibo e workflow](fase_03_aceite.json) · [Conversa e recibo](fase_03_imago_1440x900.png) · [Imagem na Biblioteca](fase_03_biblioteca_1440x900.png)

O SHA-256 do PNG é `5c9f546378186ad8fbbf28d13b8f2c20cf57c6aab4a5e10ba39898416a3fb1e6`.

### Medições da execução real

ComfyUI 0.45.0, PyTorch 2.14.0+cu130 e RTX 5090, no runtime dedicado da porta `8196`. O log do ComfyUI registrou **18,35 s**. Do despacho do worker ao recibo foram **19,49 s**, ou **20,60 s** a partir da entrada na fila.

| Métrica | Antes | Pico amostrado | Depois |
|---|---:|---:|---:|
| VRAM usada no dispositivo, `nvidia-smi` | 3,34 GiB | 29,54 GiB | — |
| RAM usada no sistema, `psutil` | 33,71 GiB | 55,21 GiB | — |
| RAM residente do processo ComfyUI, `psutil` | 0,95 GiB | 20,47 GiB | — |
| VRAM livre informada pelo ComfyUI, MCP | 30,26 GiB | — | 2,67 GiB |
| RAM livre no sistema, MCP | 61,86 GiB | — | 40,08 GiB |

Os picos vêm de 42 amostras em uma única execução. A leitura após o job ficou abaixo dos 28 GiB livres exigidos para admitir outro job. Enquanto a leitura permanecer abaixo do limite, a fila aguardará recursos. Foram preservados o runtime e o perfil medido, sem descarregar pesos ou executar outro render.

## Operação e limites

A [Home do ARTIFEX](http://127.0.0.1:5178/) usa a API em `8016` e a raiz `storage/data`. O proxy de desenvolvimento usa um token em memória e valida o contexto da requisição na API. Um processo local com acesso ao proxy consegue reproduzir os cabeçalhos do navegador. A rota interna MCP tem token próprio e fica fora desse proxy. A proteção pelo canal nativo está prevista no empacotamento.

Na [captura de Imago](fase_03_imago_preflight_1440x900.png), o perfil local está disponível e o envio aguarda a seleção do projeto e o texto do pedido.

Os checkpoints da implementação são `9d966c5` para o domínio e a integração e `1d759a6` para a interface.
