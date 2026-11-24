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
{ARTIFEX_DATA_ROOT}/
  artifex.sqlite
  projects/{projectId}/
    project.json                  # manifesto exportável, não fonte exclusiva de verdade
    assets/{assetId}/source.ext
    assets/{assetId}/thumbnail.webp
    episodes/{episodeId}/scenes/{sceneId}/takes/{takeId}/
    exports/
  staging/uploads/{uploadId}/
  staging/backups/{temporaryId}/
  recovery/uploads/
  cache/                          # descartável
  logs/                           # retenção limitada, redigidos
  backups/                        # cópia íntegra gerenciada
```

Paths de assets gravados em disco são relativos ao `DATA_ROOT` configurado e validados com `resolve()`. Não seguir symlinks fora da raiz; criar staging e mover atomicamente. A biblioteca usa IDs e manifestos, não basename do arquivo original.

Na Fase 02, `ARTIFEX_DATA_ROOT` aponta para `storage/data` por padrão. A mídia original e a miniatura são publicadas juntas em uma pasta por asset. A API registra o SHA-256 dos bytes originais e mantém o nome enviado como metadado. Se um encerramento interromper a confirmação no SQLite, a próxima inicialização move as pastas importadas sem registro para `recovery/uploads`.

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

As migrações 1 e 2 preparam e versionam o banco próprio do ARTIFEX. A revisão do projeto cobre alterações na estrutura e importações. O histórico usa `audit_events` e guarda o antes e o depois dos campos editados e a mudança de posição quando aplicável. Arquivar preserva os registros e permite restaurar. O identificador de aplicação do SQLite protege contra a abertura de bancos alheios com o mesmo nome.

A migração 4 guarda os estados completos da montagem em `timeline_revisions`, vinculados ao mesmo projeto. Os clipes guardam `assetId`, posição, início e fim exclusivo em quadros da montagem. Uma revisão recuperada volta como nova revisão. As versões de take preservam a mídia e os parâmetros associados ao recibo. Aprovações e marcadores exigem o SHA-256 exato. O backup inclui personagens, versões, marcações e revisões da montagem junto aos originais.

## Backup/export

Exportar projeto como manifesto + mídia + checksums, sem copiar pesos. Restore com verificação de hash, sem modificar projeto existente (importar como ID novo ou merge explícito). Validar espaço disponível antes de iniciar.

**Criar backup local** publica `backups/{backupId}/manifest.json` junto dos originais copiados após conferir tamanho e SHA-256. O manifesto inclui estrutura, revisão, histórico e caminhos relativos dos arquivos copiados. Cada operação cria seu próprio diretório. O restore e o pacote ZIP estão na Fase 07.
