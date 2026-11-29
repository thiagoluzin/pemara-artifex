# Fase 16 — Zoom a partir do plano salvo

27/11/2026. A configuração **Zoom do plano salvo** usa o zoom central de 1,25× do H3 Base com uma imagem inicial. O primeiro perfil cobre animação Draft horizontal, com câmera fixa e mudança de distância focal. O ensaio usa uma paisagem ilustrada e um plano de 40 mm a 50 mm. [Manual do Cinema](../docs/07_CINEMA_E_CONTINUIDADE.md)

## Do plano ao recibo

- O Cinema envia o identificador da cena e a cópia do plano selecionado. A API verifica o projeto, a cena ativa e o plano salvo antes do turno e na admissão do job. Um plano alterado pede que o criador reabra a cena. Um job admitido conserva a cópia autorizada.
- O grafo usa a imagem inicial ajustada por Lanczos e um recorte central de 819 × 461 em (102, 57) para o enquadramento final de 1024 × 576. A geração guarda o plano, o identificador da cena, o SHA-256 da âncora, o recorte e o hash do workflow.
- No Edge, a opção exige a configuração qualificada. A troca de orientação ou destino retira a seleção. O teste confere as duas guias e o corpo do pedido ao Codex. O Cinema mostra o link para a cena de origem quando o recibo traz o plano.

## Ensaio na produção

| Registro | Valor |
| --- | --- |
| Projeto | `72effe86-11ac-4e9e-8b99-1d9477c89963` |
| Cena | `12adfa9d-ce28-4b58-98f2-43d42fa2e80e` |
| Âncora copiada da galeria | `d556587d-06b2-4c16-8475-e8c9ed600042` |
| SHA-256 da âncora | `80c017c3fe0b861caa6fc2a0acee8b8321dab16db43312f94fda9d06c1f0e006` |
| Pedido Codex App Server | `70ef05a1-0393-495f-b40a-053e811a79f4` |
| Job na fila real | `ef264006-e6c7-4eff-b68b-acac80985eaa` |

A API de produção e o worker foram atualizados com a fila ociosa. O Edge pela origem local enviou o plano e o Codex retornou o job. O ensaio aguarda os recursos do H3.

O critério geométrico definido para o ensaio exige medir pelo menos 112 dos 124 quadros, escala final de 1,25× com erro máximo de 0,02×, deriva do centro de até 8 px e recuo de escala entre medições de até 0,009×. A publicação da interface no domínio depende dessa verificação. A aprovação artística cabe ao proprietário.

## Verificações

Passaram 124 testes da API, incluindo a gravação de recibo após edição da cena, e 26 testes no Edge. Também passaram o build TypeScript/Vite, Ruff, o validador de contratos e os manuais. O lint web registrou dois avisos preexistentes de Fast Refresh. O Pemara Quality Unify registrou zero erros, zero avisos no build e cinco avisos preexistentes de BOM na árvore de fontes. Os arquivos do ensaio ficam em `storage/fase_16_camera/`.
