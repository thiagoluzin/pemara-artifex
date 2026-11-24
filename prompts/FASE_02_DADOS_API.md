# PROMPT — FASE 02: Projetos, cenas, takes, assets e banco

Leia `docs/04_API_E_CONTRATOS.md`, `docs/05_DADOS_E_PROJETOS.md`, `contracts/`. Implementar SQLite WAL com migrações e testes. CRUD transacional com revision otimista, IDs opacos, path sandbox, upload validado e miniaturas. Foco: criar projeto, episódio, cena, take, registrar asset, listar biblioteca, reabrir app e recuperar tudo.

Não misture dados do Maestro e não utilize SQLite de projetos antigos. Crie fixtures do projeto demo com mídia gerada apenas se usuário fornecer; dados de texto podem ser DEMO. Teste após kill/restart, ids inválidos, path traversal, MIME falso, limite de tamanho, conflito de revision, idempotência. Registre comandos e evidência. Não implemente inferência nesta fase.
