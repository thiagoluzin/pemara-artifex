# ARTIFEX · Correção automática do fundo

A abertura da montagem ativa e a inclusão de clipes de vídeo alimentam a fila local. O job é identificado pela montagem, pelo clipe e pelo ativo original. O worker compara quadros alinhados e põe a correção na montagem quando a região se mantém verificável. Arquivos locais e o estado da revisão fundamentam a aplicação. Cada revisão registra o job e oferece o original no histórico. [Fluxo no ARTIFEX](../docs/07_CINEMA_E_CONTINUIDADE.md#corrigir-mancha-no-fundo)

## Ceramista na sessão em uso

Abrir o projeto em **Corrigir mancha no fundo** foi a única ação do teste no navegador. A interface enfileirou o job `fd9f9c33-6b78-424d-a807-4eefb7f8e948`, o worker verificou a saída e a revisão avançou de 3 para 4. São 124 quadros, 1088 × 608 e 24 fps, com correção localizada em 82 quadros e verificação do SHA-256 de saída `e9daa073e2346e7271d238289f2ae2b66780242ed0b7f4fbccd7c6c7c63c2794`. A amostra acima do cabelo em 4,75 s passou de +4,29 a +0,12 pontos de luma em relação à abertura. O ponto de entrada, a posição do clipe e a faixa de música foram preservados. [Projeto e revisão](http://127.0.0.1:5180/#projetos/6c3ff403-cc77-471a-849e-1ec9e9eafc02/corrigir-fundo/9248edb4-f5cc-4609-a0cb-074eac5627d0) · [Recibo](../storage/dev/fase_04_demo/fundo_automatico/receipt.json) · [Comparação](../storage/dev/fase_04_demo/fundo_automatico/comparacao_mancha_4_75s.png)

## Verificação em outros projetos

- Câmera fixa em 480 × 272 a 25 fps e sete segundos.
- Câmera em movimento em 640 × 360 a 30 fps e sete segundos e em 1280 × 720 a 24 fps e onze segundos.
- Mudança de iluminação geral com câmera em movimento concluiu a análise sem gerar uma variação.
- Comparação dos quadros confirma redução do brilho na área prevista e preservação do sujeito de teste. O SHA-256 do áudio AAC coincide com o original. A restauração da revisão anterior foi preservada na reabertura.

Esses casos usam o fluxo real da montagem, arquivo H.264 sintético com áudio, fila e worker locais. A suíte passou com **62 testes**. O frontend compilou, os contratos validaram requisições e recibos reais e o lint do frontend apresentou dois avisos preexistentes de Fast Refresh. A sessão da Ceramista executou com NVENC. A fila H3 em `8197` foi verificada sem prompts ativos ou pendentes. [Testes da correção automática](../services/api/tests/test_automatic_background.py)

A correção qualificada atua em H.264 progressivo de 8 bits e cadência constante com dimensões pares. O compositor registra casos em que o fundo ou o timecode ficam inconclusivos. Evidência visual na Ceramista foi conferida em quadros específicos.

```powershell
python -m pytest services/api/tests -q
npm --prefix apps/web run build
git diff --check
```
