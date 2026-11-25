# 15 — Como reaproveitar o Maestro sem contaminar o ARTIFEX

## Matriz de paridade levantada na instalação

| Maestro (fonte em `pemara/services/studio`) | ARTIFEX | Situação e prova |
| --- | --- | --- |
| `image_engines.py` e `retired_models.py` | Qwen, Qwen + Fix e HiDream em Imago. H3 Image também está no catálogo dedicado. | Quatro opções de imagem. Resoluções e orientações cobertas por contrato. O recibo Qwen confirma referência real. |
| `video_engines/registry.py`, `h3_workflow.py`, `h3_omni.py`, `h3_pika_flex.py` | H3 Base, V2, Omni e Pika no Cinema. Câmera fixa tem receita especializada. | Tipos de âncoras conferidos pelo catálogo. O teste desta implantação usa H3 Base com primeira âncora. A presença de arquivos de adapters antigos não habilita motores retirados. |
| `anchor_intelligence/` e `h3_scene_profiles.py` | Ficha de elenco, referências persistentes, estilo por texto, preparação de quadro | O seletor de estilo não qualifica automaticamente os adaptadores especializados de realismo e movimento. A qualificação de cada LoRA permanece individual. |
| Composição Qwen, YuE2, ACE-Step e perfis musicais | Musica avulso e por projeto | Consultar os recibos de Musica. Voz, conversão e consentimento ficam em Sonus. |

Evidências visuais, limites e escopo de GPU em [criação visual](../evidence/auditoria_criacao_visual_20261124.md).

## Regra: nunca editar o original

- Maestro permanece executável e fonte de comparações; ARTIFEX nasce em outro repo/pasta e portas.
- Não copiar `MASTER.py`, `services/studio/main.py`, `app/index.html` ou JS/CSS antigos como base.
- Não copiar bancos, sessões, credenciais e mídias automaticamente. Pesos e ComfyUI existentes são recursos externos até que um preflight autorize.

## Candidatos a reaproveitamento por adapter

- **H3** `maestro/pemara/services/studio/h3_workflow.py`, `h3_acceleration.py`, `video_engines/h3.py` e modelos locais — extrair contrato/workflow adaptado e validar nós de runtime.
- **Imagem** `image_engines.py`, `qwen21_workflow.py` — catálogo técnico/retirada de motores sem habilitar modelos ausentes.
- **Continuidade** `identity_continuity.py`, `anchor_intelligence/` — regras de referência, hash e identidade; converter para novo schema.
- **Qualidade** `video_inspection.py`, `video_gauntlet.py` — critérios de avaliação e marcação temporal, sem copiar UI.
- **Acabamento** FFmpeg, RIFE, NVENC, HyperFrames sob interfaces independentes e licenças adequadas.
- **Harness** `pemara_harness/` é subsistema paralelo; integrar só por contrato formal/serviço, não amarrar banco do ARTIFEX ao ledger antigo.

## Exportação/importação futura

- Somente leitura de fontes antigas. Manifest de dados com id, tipo, paths, hashes, timestamp e metadados, sem credenciais.
- Importar em pasta temporária/artifex-staging, revalidar hashes, gerar IDs novos, criar mapeamentos.
- Dry-run/relatório obrigatório e aprovação antes de mover qualquer cópia.
- Preservar original em backup (não sobrescrever take/arquivo); permitir cancelamento seguro.

## Ordem segura

1. ARTIFEX roda com dados próprios e ComfyUI DEV ou API externa read-only.
2. Testes reais de geração sob autorização, sem tocar workloads em andamento.
3. Importador apenas leitura com 1 projeto não sensível de teste.
4. Comparar vídeo/foto/áudio e hashes.
5. Só então considerar migração em lote sob backup auditado.
