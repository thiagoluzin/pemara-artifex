# Contratos

Os JSON Schemas e exemplos complementam o OpenAPI da aplicação. Eles registram o contrato de persistência e troca de dados entre frontend, Codex/MCP, workers e API.

`sqlite_schema_v1.sql` inicia o catálogo próprio do ARTIFEX. As migrações seguintes vivem em `services/api/app/persistence/migrations`. Os contratos públicos para projetos e mídia usam `project.schema.json` e `asset.schema.json`. Consulte `/openapi.json` da API local para os contratos de edição, ordenação, importação e backup.
