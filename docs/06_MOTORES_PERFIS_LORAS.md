# 06 — Motores, capacidades, estilos, perfis e LoRAs

## Oferta na sessão de criação

| Família | Controles oferecidos pela receita | Entrega |
| --- | --- | --- |
| H3 Image e Qwen-Image 2.1 | Texto, referência, avatar e pessoa quando o runtime declara as entradas necessárias | PNG 720p, 1080p, 2K ou 4K em horizontal ou vertical |
| Qwen + Fix e HiDream-O1 | Texto para imagem | Mesmas opções de entrega, matriz nativa indicada na tela |
| H3 Base e Pika Flex | Texto, primeira âncora, duas âncoras ou referência | Draft, Production, Hero e Master. 124 quadros a 24 fps |
| FastH3 V2 e Omni | V2 por texto. Omni por uma a três referências | Perfil e orientação explícitos |
| H3 com guia | Duas âncoras e quadro intermediário de câmera fixa | Fluxo especializado de continuidade |

Fonte de disponibilidade: API de motores e `/v1/cinema/options`. O teste por máquina, motor e modo está na [matriz de paridade](15_MIGRACAO_MAESTRO.md). Um estilo ou uma indicação de câmera altera o texto enviado ao modelo. A prévia ilustrativa de câmera mostra a direção solicitada.

## Separar quatro conceitos

1. **Motor/modelo:** checkpoint + inferência (H3, Qwen Image, HiDream, motor de música, voz...).
2. **Modo de operação:** texto→imagem, imagem→imagem, texto→vídeo, imagem→vídeo, primeiro/último frame, voz→voz, texto→música, etc.
3. **Perfil:** receita semântica e técnica versionada (realismo, anime, CGI, videogame; câmera, movimento, qualidade).
4. **LoRA:** arquivo/pesos adaptadores compatíveis com família e eventualmente revisão exata do modelo; não confundir estilo com LoRA.

## Metadados mínimos para uma engine

`id`, `displayName`, `mediaTypes`, `modes`, `status` (`available`, `missing_model`, `missing_nodes`, `incompatible_runtime`, `disabled`), `modelRefs`, `baseFamily`, `workflowId`, `workflowHash`, `limits` (aspect ratios, duração por take, tamanhos, n frames, FPS, steps, max refs, LoRA count, VRAM policy), `nodeRequirements`, `verifiedAt`, `license`, `source`. Exemplo em `contracts/engine-manifest.schema.json`.

## Leitura de disponibilidade

- ComfyUI `/system_stats`, `/object_info`, modelo e revisão, presets fixados; não assumir que arquivo `.safetensors` sozinho prova readiness.
- Adaptadores têm `preflight()` e `submit()`/`poll()`/`cancel()`/`collect()`.
- `Auto` verifica a intenção, estilo, referências e capacidade. Só escolhe entre engines **qualificadas**; expõe motivo. Se não houver, informa indisponibilidade e o requisito faltante.
- Caso estilo "anime" no H3 só seja efeito de prompt/LoRA e não garantia, rotular como **perfil de estilo sugerido**, não suporte físico garantido.
- Formato 16:9/9:16/1:1/4:5 pode ser recorte/pad; deve indicar se resolução é nativa, upscale ou crop.
- Duração de 60 s com motor 10 s não significa `durationSeconds=60` no workflow: gerenciar **6 takes + montagem/continuidade** com avisos e aprovação.

## Categorias de perfis

- Estilo: `cinema_realista`, `documentario`, `anime_2d`, `cartoon_2d`, `cgi_3d`, `videogame_3d`, `pixel_art`, `quadrinhos`, `produto_estudio`.
- Cinematografia: `wide`, `medium`, `closeup`, `dolly_in`, `orbit`, `tracking`, `handheld`, `slowmotion`, `steadycam`, `dramatic_lighting`. Só exibir quando motor/controlador conseguir traduzir para parâmetros e referências consistentes; diferenciar "texto de direção" de controle real.
- Movimento: `quiet`, `action`, `combat`, `pose_guided`, `first_last`, `video_ref`.
- Continuidade: `character_strict`, `costume_fixed`, `location_fixed`, `visual_references`.
- Qualidade: `draft`, `high`, `max` = presets por motor, nunca configurações universais fixas.
- Áudio: `male_narrator`, `female_narrator`, `instrumental`, `song_with_lyrics`, `cinematic_sfx`, `ptbr`, etc.

## LoRAs

- Descobrir arquivos nos diretórios autorizados de modelo/LoRA, gerar SHA-256 em cache, ler cabeçalho safetensors para família/trigger quando possível; não executar código do arquivo.
- Validar compatibilidade por metadata + regras do engine (família/revisão, sem permitir desconhecidas em automático). O OpenField `server/loras.ts` é estudo de referência, não prova universal.
- Tratar `TASK_LORA`/distill/IC-LoRA com workflow dedicado. Não colocar em lista genérica de estilos.
- Exibir cartões com miniatura licenciada, nome, categoria, modelo compatível, intensidade, trigger, origem, hash, licença e uso; modelos indisponíveis deixam o cartão desativado com explicação.
- `Importar LoRA` deve solicitar consentimento, verificar checksum, direitos e espaço; instalação separada e não automática.
- `LoRA strength` somente dentro de faixa testada; nunca forçar LoRA no motor errado.
- Catálogo pronto para múltiplas famílias, **não prometer usar “todos os LoRAs do mundo”**.

## Perfis H3

Reaproveitar documentação e lógica do `maestro/pemara/services/studio/h3_workflow.py` por adapter **sem modificar original**. Políticas de SageAttention + Spectrum e workflow ativo devem ser confirmadas em runtime. O motor autoriza suas variantes específicas; não migrar automaticamente LTX/Hunyuan só porque pastas históricas estão presentes.

## Política de otimização

Na Fase 03, o catálogo qualifica o perfil `h3_image_2560_v1` para texto em imagem no ComfyUI dedicado 0.45.0. A proporção suportada é 16:9, com 2560 × 1440 nativos. O grafo usa seis passos Euler com scheduler simple e CFG 1. A validação verifica os sete nós e os três pesos instalados. O perfil mantém a saída nativa. A indexação de LoRAs lê arquivos safetensors da pasta dedicada e registra hash, família e revisão quando presentes. A aplicação mantém a seleção de LoRA bloqueada neste perfil. [Guia oficial do H3 Image](https://docs.comfy.org/tutorials/image/minimax/minimax-h3-image)

Medições fixadas por motor/VRAM, imagem referência e seed. Testar throughput, estabilidade, consistência e qualidade humana. Diferenciar velocidade vs qualidade. Perfis só passam de `experimental` para `available` com recibo e revisão.


## Perfis de texto em imagem do Imago

O catálogo verifica o ComfyUI dedicado, os nós, as opções do sampler, os pesos e o worker. Cada pedido autorizado vincula projeto, motor, orientação e perfil. O H3 preserva o perfil legado `h3_image_2560_v1`. O Qwen-Image 2.1 usa o denoiser INT8 ConvRot, o encoder Qwen3-VL 8B e o VAE BF16 da revisão `5dc5850eb514a3685f6a03a2641728a8f7549c69`. São 40 passos Euler/simple no Qwen e seis no H3. A admissão reserva 22 GiB de VRAM para o Qwen e 28 GiB para o H3. Os dois exigem 32 GiB de RAM disponível.

O perfil expõe as dimensões nativas e as de entrega. A classificação 2K do seletor significa QHD (2560 × 1440) e 4K significa UHD (3840 × 2160). As dimensões são invertidas na vertical. A imagem parcial vem do sampler pelo WebSocket local e é identificada por tentativa e nó. O progresso chega a 100% quando o worker confirma a saída. Cancelamento, falha e nova tentativa encerram a exibição da miniatura transitória.
