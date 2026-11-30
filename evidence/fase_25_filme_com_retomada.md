# Fase 25 · Exportação de filme com retomada

Em 30/11/2026, a sessão autenticada em `artifex.pemaratech.com.br` restaurou o ZIP do projeto técnico **Travessia**. Suas três revisões de montagem continham 16 imagens diferentes e uma faixa sonora por revisão. No navegador, as revisões 2, 4 e 6 foram adicionadas na ordem **Amanhecer**, **Travessia** e **Anoitecer**. O filme chegou à revisão 3 com 48 planos visuais e três clipes de áudio. Cada sequência dura 208 segundos. O tipo de produção escolhido foi animação.

## Interrupção observada

O botão **Exportar filme inteiro** criou o pedido `5dc03ddc-1a92-41a3-bcf7-a76f25b54ead`. A interrupção foi solicitada durante a execução. O estado confirmado na interface foi **Interrompida**, com duas sequências concluídas. Após recarregar a página e voltar a **Continuação e edição**, o botão **Retomar exportação do filme** retomou o mesmo identificador. A interface terminou em **Concluída** com três sequências, duas reaproveitadas. O recibo da tentativa 2 confirma o reaproveitamento das revisões 2 e 4 e o render da revisão 6. A recuperação após perda do processo também foi exercitada em teste isolado do worker.

## Conferência do arquivo

| Medida | Resultado |
| --- | --- |
| Imagem | H.264, 960 × 540, 24 fps, 14.976 quadros |
| Som | AAC estéreo, 48 kHz, 29.952.000 amostras por canal |
| Duração de imagem e som | 624,000 s (10 min 24 s) |
| Primeira emenda | Em 207,95 s a imagem era azul e o tom era 240 Hz. Em 208,00 s a imagem era terracota e o tom passou a 360 Hz. |
| Segunda emenda | Em 415,95 s a imagem era terracota com 360 Hz. Em 416,00 s a imagem era violeta com 480 Hz. |
| SHA-256 do MP4 | `5417df3083dd2944e2f5f80a1c9efa31e32503a9cca23303a054f5416d07c034` |
| Backup restaurado | 51 mídias, três sequências, três checkpoints e o MP4 final com o mesmo SHA-256 |
| SHA-256 do ZIP da entrega | `2f84697835fc9ca20f5adac2c06777804211b29a498cc46973defc988d5c3b51` |

FFprobe mediu as duas faixas. FFmpeg decodificou o arquivo inteiro com `-xerror`. A conferência local comparou pixels e frequências de áudio dos dois lados das emendas, além de amostras no primeiro e no último segundo. O material gráfico e os tons são sintéticos e servem para identificar a ordem e a sincronização.

[Filme no domínio autenticado](https://artifex.pemaratech.com.br/v1/projects/9f47be15-bd5f-445a-9cd7-e24384dfc183/film/exports/5dc03ddc-1a92-41a3-bcf7-a76f25b54ead/media) · [Projeto](https://artifex.pemaratech.com.br/#projetos/9f47be15-bd5f-445a-9cd7-e24384dfc183/timeline)

## Repetição

Com as dependências de desenvolvimento instaladas, execute da raiz:

```powershell
$env:PYTHONPATH = 'services/api'
python -m tests.prepare_film_pilot C:/Temp/Travessia-novo.zip
python -m pytest -q services/api/tests/test_film.py
```

O primeiro comando cria um projeto com identificador novo em uma base temporária. Restaure o ZIP em **Projetos** e selecione cada revisão em **Continuação e edição** para adicioná-la ao filme. O segundo cobre ordem fixada, conflitos de edição, repetição de pedidos, pausa, validação do checkpoint por hash, regeneração de parte danificada e recuperação de um pedido encontrado em execução na inicialização.

A regressão local completa terminou com 144 testes de API aprovados e um ignorado. A jornada web no Edge passou nos 30 testes. O ZIP do piloto anterior, O último trem, também foi restaurado em uma base temporária com suas seis mídias e zero sequências de filme, como esperado para um pacote anterior à migração.

No primeiro CI desta fase, o Edge voltou a acusar perda da posição de 1,02 s ao retornar aos resultados do Cinema. A prévia iniciada ao passar o mouse agora respeita um posicionamento explícito na barra de tempo. A regressão posiciona o vídeo, passa o ponteiro sobre ele e confere que o quadro continua pausado antes de extrair a âncora.
