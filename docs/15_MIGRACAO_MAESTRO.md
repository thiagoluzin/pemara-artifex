# 15 — Como reaproveitar o Maestro sem contaminar o ARTIFEX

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
