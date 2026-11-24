# ARTIFEX · Edição da montagem e revisão do take

O projeto Ceramista da Fase 04 tinha uma imagem independente nos primeiros 48 quadros. A revisão 3 cortou 24 quadros da fonte do clipe de vídeo. O início desse clipe na montagem continuou no quadro 48.

Em uma cópia do projeto, a aba **Continuação e edição** registrou a revisão 4 pelo App Server de teste e pelo MCP. O clipe de vídeo passou ao quadro 0, com entrada na fonte no quadro 24 e saída no quadro 124. O clipe independente de áudio manteve posição e intervalo. A revisão 3 permaneceu disponível para comparação. Exportação pelo worker em 1088 × 608, 100 quadros a 24 fps, 4,166667 s, vídeo H.264 e áudio AAC. O SHA-256 do MP4 servido conferiu com o recibo, `9cbd63b090d109529cc96e30ebc1f0ca6548d32f6b53d3ee8193c8405db33220`. A restauração seguida do botão **Retirar abertura fixa** produziu os mesmos clipes na revisão 6. [Recibo do teste no navegador](../storage/dev/cut_ui_3b3a2500/receipt.json)

O modo **Refazer take** enviou o vídeo de origem, os dois quadros, a classificação e o limite de uma geração na requisição capturada no navegador. A API com App Server e ComfyUI de teste registrou um novo ativo vinculado ao original. A montagem recusou a substituição enquanto a versão estava pendente. Depois da revisão humana simulada, a substituição registrou uma nova revisão e o clipe anterior continuou no histórico. [Teste de ponta a ponta](../services/api/tests/test_cinema_generation.py)

A interface local foi atualizada no mesmo projeto de demonstração, com as duas referências alinhadas já existentes e readiness do H3 em `8197`. A revisão 3 é a revisão atual dessa sessão. A captura da requisição ocorreu antes do envio. A fila real conferiu com o estado anterior. A virada e o artefato aguardam uma geração autorizada e revisão do usuário. [Projeto no ARTIFEX](http://127.0.0.1:5180/#projetos/6c3ff403-cc77-471a-849e-1ec9e9eafc02) · [Recibo da sessão](../storage/dev/fase_04_demo/edicao_live_receipt.json)

O teste de interface reproduziu a rejeição temporária de arquivos WAL do SQLite durante leituras concorrentes no Windows. A API passou a revalidar esses caminhos quando o NTFS os reporta durante a exclusão. Depois do ajuste, 4.000 leituras com 12 threads e a comparação das revisões no navegador foram concluídas.

```powershell
python -m pytest services/api/tests -q
npm --prefix apps/web run build
git diff --check
```

Os 57 testes da API passaram e o build do frontend concluiu.
