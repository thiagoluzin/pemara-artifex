# ARTIFEX · Correção de fundo na Ceramista

Na montagem do projeto Ceramista, o clipe selecionado aponta para o vídeo de SHA-256 `3e8c3ba94c406d5975301f9e8b0273f887ebdb5f2ab09f480d279e44c52027d5`. A ação **Corrigir mancha no fundo** marcou a área acima e atrás da cabeça e usou os dois quadros alinhados da biblioteca. O worker aplicou a composição localizada seguindo o fundo visível. O teste pelo navegador acionou o mesmo formulário disponível no projeto. [Fluxo de Cinema](../docs/07_CINEMA_E_CONTINUIDADE.md#corrigir-mancha-no-fundo)

O job `fb52940b-a2fc-48fe-a71f-9c2c106b98ec` registrou a prévia de SHA-256 `7bc086589e0fb66b13d1032cf87cb4918910c13583fd1b8c7d91167887eeb1a8`. O arquivo tem 124 quadros, 1088 × 608 e 24 fps. A amostra de 16 × 16 acima do cabelo, no quadro 114, passou de +4,29 a −0,91 pontos de luma em relação ao quadro de referência. A comparação usa FFmpeg e H.264 NVENC sobre o vídeo existente. A prévia está pendente de revisão na montagem. [Comparação no quadro 114](../storage/dev/fase_04_demo/correcao_mancha/comparacao_mancha_4_75s.png) · [Recibo da prévia](../storage/dev/fase_04_demo/correcao_mancha/receipt.json)

Em uma cópia do projeto, a aprovação criou a revisão 4 e manteve a posição, os pontos de entrada e saída e o clipe de som. A revisão 3 pôde ser consultada integralmente. Na suíte da API, um take com AAC confirmou preservação por hash da faixa de áudio. O teste também conferiu a rejeição de um SHA-256 divergente e a criação de uma versão filha para um clipe ligado a um take. [Teste da API](../services/api/tests/test_background_repair.py) · [Teste no navegador](../storage/dev/mancha_ceramista_teste/receipt.json)

A opção **Corrigir mancha no fundo** aparece no topo de **Continuação e edição** junto a **Editar clipe**. O preview registrado abriu no navegador pelo botão e pelo link direto, com a aprovação visível e o mesmo ID de job. O teste conferiu o carregamento do vídeo e a navegação em 1440 e 390 px. [Acesso direto à prévia](http://127.0.0.1:5180/#projetos/6c3ff403-cc77-471a-849e-1ec9e9eafc02/corrigir-fundo/9248edb4-f5cc-4609-a0cb-074eac5627d0)

```powershell
python -m pytest services/api/tests -q
npm --prefix apps/web run build
git diff --check
```
