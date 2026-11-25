# 10 — Projetos open source a estudar, extrair e adaptar

## Aplicações selecionadas para o percurso de produção

OpenField orienta a escolha visual de câmera. IV Studio orienta o elenco recorrente. O guia [Imagination Studio / Slate](https://github.com/Keys-Wasserman/Imagination-Studio-by-keys-Wasserman/blob/main/docs/user-guide.md) descreve organização por cena, elenco, locação e plano. [OpenX Flow](https://github.com/OpenX-Inc/flow) documenta o encadeamento pelo último quadro. A implementação ARTIFEX usa seus próprios registros de mídia e o worker H3. O Imago já usa React Konva para editar a seleção e adota o fluxo de edição regional e expansão estudado no InvokeAI. As revisões, licenças e atribuições das integrações estão no [registro de extrações](EXTRACOES.md).

**IMPORTANTE:** esses repositórios são fontes técnicas, não “bases que serão coladas juntas”. O código da aplicação principal será novo. Clonar com `scripts/baixar_referencias.ps1` apenas em `_references/`, usar commits fixados em `references/open_source_lock.json`, não instalar dependências, não executar scripts sem revisão.

## Prioridades

### A. IV Studio — https://github.com/hollisorg/iv-studio

Licença do repositório: **MIT** (ver arquivos de terceiros). É o estudo prioritário de experiência de produto (filmes, projetos, personagens, shots, voice/music, templates, LoRAs, agentes e revisão por take). **O que aprender:** modelos de dados, métodos de montagem, inspector, organização de projetos, integração com ComfyUI, UX do fluxo filmes. Não copiar marca, imagens comerciais ou demonstrações de terceiros.

Riscos: é Electron e bastante integrado; **não copiar shell Electron inteiro para Tauri**. Identificar módulos independentes reaproveitáveis com licença. Diretório de estudo, sem alterar upstream.

### B. OpenField — https://github.com/wexloops/openfield

Licença: **MIT**. Prioritário para Comfy API v2, presets, câmera, Scene Director, Cast, Stage 3D, comparador/lojas de LoRAs, workflow JSON e controle de jobs. Arquivos para inspeção: `server/engine.ts`, `server/loras.ts`, `server/scene.ts`, `server/graphs/`, `src/catalog.ts`, `src/stage*.ts`, `src/Loras.tsx`.

Riscos: modelos/workflows e custom nodes são específicos; requisitos no README incluem ComfyUI 0.38+ e GPU de vídeo de 24 GB+. **Não atualizar o ComfyUI do Maestro** para adaptar OpenField; testar runtime DEV isolado ou usar apenas lógica independente.

### C. InvokeAI — https://github.com/invoke-ai/InvokeAI

Licença principal do repo: **Apache-2.0**; auditar licenças dos componentes/subprojetos, modelos e pesos. Prioritário como *referência* de Canvas, inpainting/outpainting, segmentação, seleção por máscara, camadas e gestão de imagens. O ARTIFEX implementou o editor com React Konva e salva cada correção ou expansão como nova versão. Não copiar o backend completo do InvokeAI nem assumir compatibilidade com H3/ComfyUI.

### D. Comfy API Proxy — https://github.com/Comfy-Org/comfy-api-proxy

Licença: **MIT**. Avaliar acesso a operações e eventos padronizados, sem inventar endpoints, e isolamento do runtime. Conferir compatibilidade com ComfyUI instalado. Se incompatível, adapter via API nativa padrão até qualificação.

### E. React Konva — https://github.com/konvajs/react-konva

Licença: **MIT**. Ferramenta de UI canvas com interações, bounding box/transform, máscara e elementos. Validar desempenho e necessidade de WebGL/OffscreenCanvas antes de escolher para arquivos gigantes.

### F. OpenTimelineIO — https://github.com/AcademySoftwareFoundation/OpenTimelineIO

A API usa a distribuição OpenTimelineIO 0.18.1 (Apache-2.0) para exportar a revisão selecionada em OTIOZ, com os cortes, as lacunas, as faixas e suas mídias. O FFmpeg renderiza o vídeo de exibição. O teste reabriu o pacote no programa oficial `otiotool` e conferiu os quadros e os hashes das mídias. [Montagem de exemplo](../evidence/artifex_comunidade_montagem.otioz)

## Referências adicionais apenas para estudo

- Drama Studio — GPL-3.0, **não copiar código para produto fechado** sem obrigação de copyleft analisada.
- AI Video Production Editor — GPL-3.0-or-later, mesma restrição. Inspirar fluxo, não importar trechos.

## Matriz de aproveitamento

| Recurso | Referência prioritária | Abordagem ARTIFEX |
|---|---|---|
| Projetos e elenco | IV Studio | Ficha própria por personagem e cena, com figurino e referências que abrem no Cinema |
| Catálogo de LoRAs e compatibilidade | OpenField | Identificação da família dos tensores e verificação por modo e SHA-256 no Pika Flex |
| Direção de câmera, preset de cena | OpenField | Catálogo de direção textual adaptado. O H3 Base também oferece zoom central guiado, testado em Draft horizontal |
| Canvas de edição/inpainting | InvokeAI + React Konva | Pincel, borracha, zoom e máscara reeditável. Correção regional e expansão salvas em novas versões |
| Música, vozes, aprovações de agente | IV Studio | Criar adapters de áudio e MCP |
| Comfy runtime e eventos | Comfy API Proxy | Avaliar integração por serviço separado |
| Timeline e exportação | OpenTimelineIO + FFmpeg | Exportação por revisão com mídias em OTIOZ e renderização em MP4 pelo FFmpeg |

## Processo de extração aprovado

1. Pin SHA, coletar LICENSE, THIRD_PARTY_NOTICES e testes do módulo.
2. Registrar `source file`, `commit`, `license`, `what/why`, dependências, testes e mudanças em `docs/EXTRACOES.md`.
3. Preferir interfaces/contratos e tradução de conceitos em vez de copiar grandes pastas.
4. Se copiar arquivo MIT/Apache, preservar copyright/aviso/licença no pacote final, identificar mudanças.
5. Rodar teste isolado, registrar benchmark/artefato, só então integrar em runtime DEV.
6. Qualquer atualização upstream deve passar novamente por revisão de licença, API e regressão.

**Uma licença permissiva do aplicativo não autoriza redistribuição irrestrita dos pesos de modelos, fontes, imagens, vozes ou arquivos de exemplo.**
