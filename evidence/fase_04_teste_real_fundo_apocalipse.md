# ARTIFEX · Correção automática em um take de produção

Em 24 de novembro de 2026, foi importada uma cópia de `b2284fa3_001.mp4`, o T04 do bloco 02 de *Apocalipse do Mal*. O take tem 10 segundos, 240 quadros a 24 fps, 1344 × 768 e áudio original. A revisão de origem registra um avanço curto de câmera com reenquadramento. O SHA-256 do original foi conferido antes e depois da execução. [Comparação no ARTIFEX](http://127.0.0.1:5180/#projetos/c42a44ca-eed8-454b-a163-92fdf0822d22/corrigir-fundo/f38635fa-d839-4776-9c91-77c7724be3e4)

A inserção do clipe inteiro na montagem enfileirou a análise. O worker identificou as regiões, ajustou 41 quadros com rastreamento e aplicou o resultado na revisão 3. A revisão 2 continua acessível e a comparação em **Continuação e edição** carrega os dois arquivos. O job `c30706ec-e423-4ec9-b808-35d81c1de643` concluiu em cerca de sete segundos de worker e a revisão segue disponível para avaliação visual. [Recibo](../storage/dev/teste_fundo_real_apocalipse_T04/receipt.json) · [Tela do ARTIFEX](../storage/dev/teste_fundo_real_apocalipse_T04/antes_e_depois_artifex.png)

Em 4,96 s, o ajuste clareou uma região escura no canto inferior esquerdo. Nos 1.010 pixels de maior ajuste na análise reduzida, o desvio médio absoluto de luma caiu de 9,09 para 3,33 pontos em relação aos quadros vizinhos alinhados. O FFprobe confirmou o mesmo tamanho, a mesma contagem e cadência de quadros e os mesmos metadados de áudio. O hash dos pacotes de áudio coincidiu integralmente. [Quadro comparativo](../storage/dev/teste_fundo_real_apocalipse_T04/comparacao_4_96s.png)

A execução do teste local utilizou a API do ARTIFEX para importar e inserir o clipe, Playwright para verificar os dois players e FFprobe e FFmpeg para conferir a mídia.

```powershell
python storage/dev/teste_take_real_apocalipse_artifex.py
```
