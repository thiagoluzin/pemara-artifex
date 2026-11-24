# PROMPT — FASE 03: EngineRegistry, LoRAs e ComfyUI isolado

Leia `docs/06_MOTORES_PERFIS_LORAS.md`, `docs/14_GPU_E_OPERACAO.md` e contrato de engine. Implemente EngineRegistry (capabilities reais), indexador LoRA seguro por metadata, perfil versionado, validation `Auto`/manual, job lifecycle persistido e adapter ComfyUI de mínima superfície. ComfyUI do Maestro NÃO deve ser atualizado nem modificado.

Comece com FakeComfyServer nos testes (simula status e metadados, sempre rotulado fixture); nenhuma mídia fake na biblioteca real. Só após aceite do proprietário e preflight, smoke de um job real com modelo instalado; output verificado hash+ffprobe/Pillow. Qualquer runtime/version incompatível resulta status unavailable. Policy GPU com lock/ownership e estado WAITING_FOR_RESOURCES; não interromper Inkling ou outros processos.

Registrar evidência e perguntas abertas; não adicionar novos modelos por iniciativa própria.
