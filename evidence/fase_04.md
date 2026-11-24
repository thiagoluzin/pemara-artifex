# ARTIFEX — Fase 04 em 24/11/2026

## Entrega

- **Cinema** vincula personagens a referências do projeto e registra versões de takes com os parâmetros e o recibo disponíveis. A comparação usa ambos os vídeos na mesma posição. As marcações e as decisões humanas são vinculadas ao SHA-256 da versão.
- **Continuação e edição** mostra quatro faixas, permite arrastar, cortar, reposicionar e ajustar volume. Cada alteração grava uma revisão. O usuário pode consultar ou restaurar uma anterior e exportar o MP4 de uma revisão específica.
- A edição em linguagem natural usa a ponte Codex App Server e três ferramentas MCP da montagem. O host verifica a autorização do turno, a revisão atual e o clipe selecionado. A proposta aplicada é registrada junto à nova revisão. A aba também oferece a geração H3 com referências quando o runtime de vídeo correspondente está disponível.
- O exportador usa FFmpeg local em processo separado. Confere os hashes das fontes e valida dimensões, quadros, FPS, duração e codecs do resultado. O perfil de exportação é de 24 fps, H.264 e AAC quando há áudio. O ajuste ao quadro usa Lanczos para reduzir quando necessário e preserva mídias menores dentro do quadro. [Filtros FFmpeg](https://ffmpeg.org/ffmpeg-filters.html)

## Verificação

| Verificação | Resultado |
|---|---|
| `python -m pytest services/api/tests -q --tb=short` | 52 testes passaram no workspace com o adaptador de Cinema em desenvolvimento. |
| Mesma suíte em checkout da fase | 39 testes passaram a partir da base confirmada da Fase 03 com as mudanças da Fase 04. |
| Build e lint da interface | TypeScript, Vite e ESLint passaram no checkout de verificação da fase. |
| App Server simulado via MCP stdio | O pedido “Corte o primeiro segundo deste clipe” alterou a entrada do vídeo de 0 para 24 quadros. A revisão 2 continuou acessível e a repetição da ferramenta devolveu a mesma revisão. |
| App Server instalado | A ponte conectou a sessão da conta e validou as oito ferramentas MCP em um thread efêmero. A verificação de conexão terminou antes do envio de um pedido ao modelo. |
| Edge, com a mídia local da ceramista | Comparação de versões, marcador no quadro 48, pedido de corte, prévia da revisão anterior e exportação verificados. |
| FFmpeg e prévia HTTP | O resultado teve 148 quadros, 24 fps, 1088 × 608 e 6,166667 s. O hash conferiu com os bytes servidos pelo ARTIFEX. |

O teste de navegador usou a imagem de abertura e o vídeo revisado da ceramista. Um tom curto foi produzido para verificar a faixa de áudio. As duas versões do take mantiveram o estado pendente de revisão humana.

O MP4 tem SHA-256 `ecfc402256bdff5bff0eba556802fd7dfbde3b6c8ebb737865c1e88381cb8845`. [Recibo e revisões](fase_04_aceite.json) · [Cinema](fase_04_cinema.png) · [Timeline](fase_04_timeline.png) · [Exportação](fase_04_exportacao.png)

As duas montagens podem ser reproduzidas diretamente. A revisão 2 tem 172 quadros e 7,166667 s. A revisão 3 tem 148 quadros e 6,166667 s. Ambas têm áudio AAC e foram verificadas por SHA-256. [Revisão 2](http://127.0.0.1:5180/v1/projects/6c3ff403-cc77-471a-849e-1ec9e9eafc02/timeline/exports/ab7b960e-06fe-4dbc-95bc-7a65464ac939/media) · [Revisão 3](http://127.0.0.1:5180/v1/projects/6c3ff403-cc77-471a-849e-1ec9e9eafc02/timeline/exports/b55e47eb-dc4a-4672-b028-400399a9473e/media)

A demonstração local foi aberta em uma raiz de dados própria. O App Server instalado foi conectado após a demonstração. A geração de vídeo está disponível no produto quando o perfil H3 está configurado. Esta validação reaproveitou mídias prontas. [Projeto de demonstração](http://127.0.0.1:5180/#projetos/6c3ff403-cc77-471a-849e-1ec9e9eafc02)

Checkpoints de código `98fd65d` para persistência, MCP e exportação e `b9dea04` para a interface.
