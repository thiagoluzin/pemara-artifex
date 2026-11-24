# 05 — Dados, estrutura de projeto e versionamento

## Objetivo

Usuário pode abrir "Yu Yu Hakusho", ver personagens aprovados, cenas, takes, imagens, trilhas e continuar de onde parou, sem arquivos órfãos ou identidades mudando silenciosamente. A aplicação oferece ferramenta de criação; referência a personagem/obra existente não concede direitos sobre imagens, músicas ou vozes de terceiros.

## Entidades

- `Project(id, name, kind, aspectRatio, createdAt, updatedAt, revision, archivedAt)`
- `Episode(id, projectId, title, number, order)`
- `Scene(id, projectId, episodeId, title, direction, locationId, order, targetDuration)`
- `Take(id, sceneId, title, direction, styleProfileId, engineIntent, continuityState, revision)`
- `TakeVersion(id, takeId, parentVersionId, artifactId, parametersSnapshot, status, humanReview, createdAt)`
- `Asset(id, projectId?, kind, sha256, size, mime, metadata, relativePath, createdAt, sourceAssetIds[])`
- `Character(id, projectId, name, referenceAssetIds, appearanceContract, costumeProfiles, voiceProfileId?)`
- `Location(id, projectId, name, referenceAssetIds, lookContract)`
- `StyleProfile(id, name, family, compatibleEngines, params, version)`
- `LoraAsset(id, pathId, sha256, family, compat, license, triggerWords, version)`
- `AudioProfile(id, projectId, type, voiceAssetId?, consentRecordId?, provider, settings)`
- `Timeline(id, projectId, revision, fps, width, height)` + `Track` + `Clip`.
- `Job(id, requestId, status, progress, owner, engineId, startedAt, finishedAt, error, receiptId)`
- `AgentProposal(id, projectId, source, changeSet, status, requestedAt, reviewedAt)`.

Não usar nomes de personagem como chave primária; nome pode ser igual em projetos distintos. `Asset` é imutável após hash; alterações geram novo `Asset` e vínculo de derivação.

## Estrutura em disco (configurável)

```text
{ARTIFEX_DATA}/
  artifex.sqlite
  projects/{projectId}/
    project.json                  # manifesto exportável, não fonte exclusiva de verdade
    assets/{assetId}/source.ext
    thumbs/{assetId}.webp
    episodes/{episodeId}/scenes/{sceneId}/takes/{takeId}/
    exports/
  staging/{jobId}/
  cache/                          # descartável
  logs/                           # retenção limitada, redigidos
  backups/                        # cópia íntegra gerenciada
```

Paths de assets gravados em disco são relativos ao `DATA_ROOT` configurado e validados com `resolve()`. Não seguir symlinks fora da raiz; criar staging e mover atomicamente. A biblioteca usa IDs e manifestos, não basename do arquivo original.

## Projetos e continuidade

- **Bíblia do projeto:** estilo global, paleta, referência de cenário, época, visual realista/anime/CGI/games, elenco, referências e identidade de áudio.
- **Personagem:** traços visuais persistentes, vestimenta, acessórios, voz, permissões, versões de referência, imagens aprovadas.
- **Cena:** ação, tempo, locais, personagens presentes, estado de continuidade (roupa, desgaste, posição, clima, luz, props) e plano de câmera.
- **Take:** um segmento gerado (nativo), não necessariamente o episódio inteiro; versões acompanham revisões sem sobrescrever o original.
- **Extensão:** quando motor suportar, usar frame final e contexto; guardar o vínculo e informar limites de consistência.
- **Montagem:** timeline referencia `assetId` + subranges, não copia vídeo a cada corte.

## Controle de aprovação

DRAFT/REFERENCE_PENDING/APPROVED/REJECTED (com motivo). Nada substitui asset aprovado; aprovações valem para versão e digest exatos. A avaliação automática recomenda, não dá veredito definitivo de identidade/qualidade.

## Banco e migrações

Use SQLite WAL + foreign keys + transações. `schema_migrations` versionado. `revision` otimista, versão `INTEGER`. Todo evento importante gera `audit_events` e `job_events`. Teste kill/restart para que job não perca identificação. Provar que reabrir app preserva estado.

## Backup/export

Exportar projeto como manifesto + mídia + checksums, sem copiar pesos. Restore com verificação de hash, sem modificar projeto existente (importar como ID novo ou merge explícito). Validar espaço disponível antes de iniciar.
