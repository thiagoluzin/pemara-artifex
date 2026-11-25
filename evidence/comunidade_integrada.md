# Integrações da comunidade no ARTIFEX

Verificação de 25/11/2026 na sessão local da aplicação. O projeto de demonstração é **Oficina ao anoitecer · integração ARTIFEX**, identificador `ee8bae01-b86c-4d52-b4db-f3a06a84edf7`.

## Imago

O editor usa React Konva 18.2.14 e Konva 9.3.22. Pincel, borracha e zoom operam sobre a seleção que o Imago guarda como mídia do projeto. A correção e a expansão geram novas versões. O teste reabriu a máscara salva no Edge e comparou os RGBA do original, máscara e saída. Dos 165.888 pixels de origem, 2.691 mudaram, todos dentro da máscara. Na expansão de 576 × 288 para 640 × 360, os 165.888 pixels centrais permaneceram idênticos e foram acrescentados 64.512 pixels. Evidências detalhadas em [máscara](imago_edicao_mascara.md) e [expansão](imago_expansao_bordas.md).

## Cinema e elenco

A ficha de Íris na cena **Turno da noite** foi editada pela interface. O Edge salvou o colete de trabalho azul com faixa refletiva e as duas referências, abriu o Cinema e recarregou a página. O pedido conservou cena, direção, nome, aparência, figurino e ordem das imagens ao trocar H3 Base por Pika Flex no modo de referência. O texto de **Recuo com revelação** acompanhou o pedido enviado pelo Codex App Server.

O índice leu os arquivos locais. No modo Pika de referência, o arquivo Ref2VA correspondeu ao SHA-256 `de3745ceb7d8d5c20898dd8fa3a05f1c0b00089ccd55297b2a8bab95c766b0e0`. O FL2VA apareceu reservado a outro modo e a LoRA Qwen apareceu como família incompatível. A checagem do runtime exige o hash qualificado para habilitar o modo Pika. No H3 Base o zoom central tem guias de abertura e encerramento. A medição da [amostra do zoom](cinema_zoom_central.md) confirmou 1,2499× no quadro 123.

## Montagem

O Edge baixou a revisão 2, com quatro faixas, da aba **Continuação e edição**. O programa oficial `otiotool` 0.18.1 abriu o [pacote OTIOZ](artifex_comunidade_montagem.otioz) e o regravou como OTIO. Foi conferida a existência das mídias extraídas pelo comando `--verify-media`. Cada referência do arquivo regravado foi comparada aos bytes da biblioteca por SHA-256. A faixa de vídeo tem 92 quadros a 24 fps. Voz, música e efeitos estão vazias neste exemplo. Um teste da API inclui mídia de áudio em uma revisão independente.

| Clipe | Início na montagem | Fim exclusivo | Entrada na fonte | Saída exclusiva |
| --- | ---: | ---: | ---: | ---: |
| Cidade expandida | 0 | 16 | 0 | 16 |
| Lacuna | 16 | 20 | — | — |
| Cidade com zoom | 20 | 80 | 5 | 65 |
| Cidade expandida | 80 | 92 | 0 | 12 |

Depois da revisão automática 3, a revisão 2 foi selecionada novamente no Edge. Todos os membros do novo pacote tinham conteúdo idêntico ao da primeira exportação. O pacote de 826.926 bytes tem SHA-256 `74fe4fa0cef666019defbe6dd1dbd7984bb8aa852f6ddbc7ce4b574bbbc01a11`. A imagem usada duas vezes aparece uma vez em `media/`. O volume por clipe fica nos metadados ARTIFEX. A aplicação de destino determina como esses metadados serão usados na mixagem.

Para abrir em um editor que aceite apenas a extensão `.otio`, extraia o pacote e abra `content.otio` ao lado da pasta `media`.

## Verificação de engenharia

- `python -m pytest services/api/tests -q --tb=short` concluiu com 107 testes aprovados e um pulado. Os casos novos exercitam duas revisões OTIO, escopo de projeto e cena, conflito de revisão, compatibilidade de família e verificação de hash.
- `npm --prefix apps/web run build` passou, incluindo as checagens TypeScript. O ESLint passou com dois avisos preexistentes de Fast Refresh.
- Os registros de origem, licenças e adaptações estão em [EXTRACOES.md](../docs/EXTRACOES.md). Os contratos de integração estão em [04_API_E_CONTRATOS.md](../docs/04_API_E_CONTRATOS.md).
- A suíte de interface isolada no Edge passou nos 17 testes, incluindo a edição da ficha, o link de cena e a reabertura com as referências na ordem salva.

## Ensaio adicional de geração

O pedido de Íris foi aceito pelo Codex App Server no projeto da demonstração e o worker assumiu o job `e6237bac-a57d-46c4-b915-adb5a30a82c3`. Às 09:54 UTC de 25/11, seu estado era `WAITING_FOR_RESOURCES`. A admissão mediu 9534 MiB livres de VRAM para 22528 MiB exigidos, e 34153 MiB livres de RAM para 56320 MiB exigidos. Em nova consulta às 08h34 de 25/11/2026 (Brasília), a API ainda informava `WAITING_FOR_RESOURCES`, etapa `INSUFFICIENT_RESOURCES`, com 9.364 MiB livres de VRAM e 38.871 MiB livres de RAM. O recibo ainda estava vazio. Falta verificar o MP4 deste job e conferir como a personagem aparece com o figurino e as duas referências. [Estado atual do job na API local](http://127.0.0.1:5180/v1/generations/e6237bac-a57d-46c4-b915-adb5a30a82c3).
