# Serviços

`api/` contém API FastAPI local (domínio, contratos, persistência). `worker/` contém jobs, adapters ComfyUI/FFmpeg/áudio e GPU admission. `mcp/` publica ferramentas ARTIFEX aos clientes de agente autorizados. Sem escrita direta de dados entre serviços; usar contratos versionados.
