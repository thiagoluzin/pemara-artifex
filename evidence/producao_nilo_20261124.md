# Nilo na oficina — teste final de produção local

A cena **A oficina** contém o personagem Nilo, duas versões de **A saudação** e um take de continuação. Foram autorizadas três gerações H3 com o avatar sintético pré-existente. A e B partiram da mesma imagem Qwen copiada pela Galeria. A continuação C partiu do quadro 123 decodificado de A. Os três turnos passaram pela UI, Codex App Server, MCP, worker e ComfyUI dedicado. A preparação da estrutura do ensaio e o registro das versões usaram a API pública do ARTIFEX.

[Revisar a cena](http://127.0.0.1:5180/#projetos/ad48b66b-7328-417c-821a-035e0edbe4b4/cena/3f2eb427-a331-45fa-91f9-045f73ecfbdb) · [Reproduzir a montagem na Biblioteca](http://127.0.0.1:5180/#biblioteca/ad48b66b-7328-417c-821a-035e0edbe4b4/video/30f4e2f0-b48b-4d49-b94b-21bedb67aec3)

| Versão | Job | SHA-256 do MP4 | Fila / execução | VRAM livre antes / após | RAM livre antes / após |
| --- | --- | --- | --- | --- | --- |
| A | `4108eee8-7feb-42d6-8062-572ff99718b9` | `2fd7bce3703d609c60a25626230a7ae4605e64ac897d0ee63381d2e4428d2c6e` | 30.0 / 64.5 s | 5.87 / 5.88 GiB | 42.21 / 42.41 GiB |
| B | `0d1303cd-7bf3-4a5b-a55e-a1771c90834c` | `cc8374874e6cb30a140e20f62d5fa904bb6421b7f035c719fa610cbf90068aab` | 28.1 / 60.4 s | 5.88 / 5.72 GiB | 42.45 / 42.47 GiB |
| C | `81eecdac-44e5-4ced-849a-eac07812a055` | `6ae3f25a503e27a43387543a910401f55cd4ef24f4a23214d2da310898d34764` | 30.4 / 60.0 s | 5.87 / 5.87 GiB | 42.42 / 42.05 GiB |

Hardware medido: RTX 5090, ComfyUI 0.45.0, PyTorch 2.14.0+cu130. H3 Base Draft, animação, 1024 × 576, 124 quadros a 24 fps por take. Houve espera por recursos. As filas dos runtimes dedicados foram verificadas antes da descarga de cache ocioso. Leituras pontuais não medem pico de consumo.

## Confirmações

- Cópia da galeria e original com IDs distintos e os mesmos bytes. Dois vídeos distintos gerados com a referência da ficha do personagem.
- Comparador no Edge com as duas versões carregadas. O link da cena continuou selecionando a cena correta após recarregar. A API e o worker foram reiniciados com fila vazia e as versões permaneceram acessíveis.
- O PNG usado em C corresponde pixel por pixel ao quadro 123 decodificado de A. O primeiro quadro **gerado** de C já apresenta uma diferença média RGB de aproximadamente 4 níveis em 255 por canal em relação a essa âncora.
- Montagem de ensaio de A + C pela API de timeline em uma base isolada, com revisão técnica local. A exportação da revisão 2 resultou em H.264, 248 quadros, 24 fps, 10,333 s, 1024 × 576, sem áudio. O SHA-256 da prévia é `37b6cc97687f44200d23222b322808f773359edc2f1a6db2471f32ebb552851b`. A Biblioteca da sessão principal abriu o MP4 e o player confirmou 10,333 s.
- Na primeira execução, as três versões ficaram com revisão artística pendente. A tem artefatos circulares e C apresenta mudança de cor no rosto do personagem. B ficou disponível no comparador. O ensaio comprova transporte da referência e persistência, com limitações visuais na geração.

## Regressões

`python -m pytest services/api/tests -q`: 96 passaram; o E2E optativo de Sonus foi executado separadamente com `ARTIFEX_RUN_SONUS_UI=1` e passou. No Edge, 14 testes de Home passaram na sessão principal e os dois de workspace passaram com dados isolados. Build e TypeScript aprovados; ESLint retornou dois avisos de Fast Refresh. Os testes da nova API cobrem hash, idempotência, escopo de projeto, quadro inválido, preservação do original e bloqueio de inserção de versão pendente na montagem.

## Escolha do proprietário em 25/11/2026

O proprietário escolheu `0d1303cd` depois de abrir o comparador autenticado no ARTIFEX web. Foi gravada a aprovação da V2 de **A saudação**, identificador `76024268-d5bf-4702-b8bb-b14491c05b2f`, com o MP4 e o SHA-256 de B acima. A montagem foi criada em 1024 × 576 a 24 fps. O take original entrou no quadro 0 e ocupa 124 quadros.

A correção automática de fundo pelo compositor local criou a revisão 3. Foi restaurada a revisão 2 como revisão atual 4 para conservar o MP4 exato escolhido. A revisão 3 e a mídia derivada seguem no histórico. A interface web e as consultas `GET /v1/projects/{projectId}/cinema` e `GET /v1/projects/{projectId}/timeline` confirmaram a aprovação e o vínculo com o original na revisão 4. [Abrir montagem atual](https://artifex.pemaratech.com.br/#projetos/ad48b66b-7328-417c-821a-035e0edbe4b4/timeline)
