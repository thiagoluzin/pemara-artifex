# Contratos

Os JSON Schemas e exemplos complementam o OpenAPI da aplicação. Eles registram o contrato de persistência e troca de dados entre frontend, Codex/MCP, workers e API.

`sqlite_schema_v1.sql` inicia o catálogo próprio do ARTIFEX. As migrações seguintes vivem em `services/api/app/persistence/migrations`. Os contratos públicos para projetos e mídia usam `project.schema.json` e `asset.schema.json`. Consulte `/openapi.json` da API local para os contratos de edição, ordenação, importação e backup.

As operações copy-to-project e frames recebem IDs e devolvem Asset. O OpenAPI inclui CopyRequest e FrameRequest. A API exige autenticação de sessão, limite JSON e idempotência por requestId. Exemplos e códigos de retorno estão no [capítulo 04](../docs/04_API_E_CONTRATOS.md).
