# Fase 24 · Cinema e exportação do piloto O último trem

Em 30/11/2026 o teste usou o gateway autenticado, o projeto `8913684d-ddfc-4b53-b245-a2c616985501` e a revisão 6 da montagem.

## Take original

O pedido `917c5396-0b20-4427-8a98-beb85f4fd860` entrou em execução às 13h55min40s UTC e recebeu o estado interrompido às 13h58min03s UTC. O teste de regressão reproduziu a janela entre a consulta ao histórico e a consulta à fila. O worker corrigido aguarda o histórico do mesmo prompt. O teste também cobre uma falha de conexão durante a espera e a expiração de um prompt cuja ausência o motor confirma.

O processo do Cinema já havia reiniciado no momento do reparo. A conferência usou o workflow completo embutido no MP4, incluindo a seed, o arquivo da pasta do pedido e a cópia registrada na biblioteca. O vídeo original e a cópia têm o mesmo SHA-256, `848307fa0a80c526b4c459eed1c8ac4474a026209046984643c05f3e5b17e2d1`. O recibo recuperado referencia a mídia existente `568067b9-1916-4456-be22-74c7adc82b95` e mantém o evento anterior no histórico. O Cinema passou a exibir **Vídeo gerado** e **Baixar vídeo** para esse arquivo.

## Exportação pelo domínio

O novo pedido de Cinema `b76d03fa-e43e-409e-9c67-aebb0ac17b66` foi submetido na mesma sessão autenticada, com perfil H3 Base Production e tipo live action. A fila aguardou a disponibilidade da RTX 5090. A amostragem teve 14 passos e o motor registrou 111,67 s de execução. O worker concluiu o pedido e o domínio exibiu automaticamente **Vídeo gerado** com a mídia `52354d8a-eab5-4586-8db5-f145771ec868`. O recibo registra 124 quadros a 24 fps e SHA-256 `f615c8308022d3014c960e1de23e639f7de3a7a01c3dbb6fded02380186f421c`. A janela após 120 s foi exercitada separadamente no teste de regressão.

Em **Projetos → Continuação e edição → Prévia e exportação da revisão**, a nova exportação live action concluiu com Lanczos e NVENC. A revisão contém os dois takes com a emenda no quadro 110 e a faixa contínua do Sonus. A inspeção comparou o mesmo trecho inicial com FFmpeg `cropdetect=limit=22:round=2` e conferiu a duração e as faixas com FFprobe.

| Medida | Exportação anterior | Exportação corrigida |
|---|---|---|
| Identificador | `af078024-96c4-4c36-adf5-e4a78b5c6fcc` | `7ebad3d0-dc25-43a0-a88f-ca1ca68f2c59` |
| Imagem ativa a 1,46 s | 1088 × 608 em (416, 236) | 1920 × 1080 em (0, 0) |
| Duração | 234 quadros, 9,75 s | 234 quadros, 9,75 s |
| Áudio | AAC estéreo | AAC estéreo |

O SHA-256 da faixa AAC copiada de cada MP4 foi `4be5afcc425f1d014a2374e4d62af58dcb03257b7fddb79dce77cf0137a9d20c`. O novo MP4 tem SHA-256 `6a836499a7091384a4b7d4b6b95cf3e59578ebe6c128c9b291d2ad72addef40d`.

## Verificação local

O comando `python -m pytest -q services/api/tests` passou com 142 testes e dois pulados. Os testes de enquadramento decodificam a imagem e medem o retângulo de pixels ativos para fontes 16:9, H3, 4:3 e verticais. O validador do blueprint e o Ruff passaram.

Ao reativar o host, um PID antigo reutilizado pelo Windows estava visível sem horário de início acessível. A verificação de posse em `dev_session.ps1` agora ignora esse registro. O estúdio iniciou normalmente pelo lançador configurado.

A jornada no Edge passou com 30 testes na segunda execução. Na primeira, a continuação do Cinema excedeu a espera de 5 s. O primeiro job do GitHub Actions instalou Ruff 0.17.6 e encontrou 128 diferenças de lint frente à execução local. O arquivo de dependências de desenvolvimento agora fixa o Ruff 0.15.13 usado na validação local.

Na execução seguinte, o teste do Sonus tentou iniciar o Vite antes da instalação das dependências da interface. O fluxo do Windows agora executa `npm ci` antes dos testes da API que abrem o navegador.
