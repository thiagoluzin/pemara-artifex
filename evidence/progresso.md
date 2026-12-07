# ARTIFEX — Progresso

**07/12/2026. Atualização para o GitHub.** Consolidadas a interface simplificada, a configuração do quadro-mestre de luz por projeto e a retirada dos motores desativados pelo proprietário. A passagem para publicação corrigiu a seleção do Cinema sem `profileId` e preservou os registros históricos de licença. A jornada isolada no Edge passou em 35 testes. O frontend, o Ruff, o blueprint e os manuais passaram nas verificações locais. A revisão de publicação conferiu 60 commits anteriores, cinco logs do Actions e os hashes dos seis anexos das releases técnicas. Os testes usaram fixtures locais para os motores.

**27/11/2026. Fase 16.** O Cinema recebeu o zoom central ligado ao plano da Câmera 3D. A API e o worker foram atualizados, e o ensaio real aguarda RAM e VRAM. [Evidências da Fase 16](fase_16_camera.md)

**26/11/2026. Fase 15.** A ponte do Codex voltou a funcionar após uma troca de versão do executável no Windows. O piloto de Nilo renderizou na RTX 5090, foi reproduzido em sequência e reabriu no take **O contraplano** com âncora e recibo. A revisão artística e o aceite com conta real do Maestro no domínio seguem pendentes. [Evidências da Fase 15](fase_15_aceite_cinema.md)

**26/11/2026. Fase 14.** O Cinema permite escolher, ordenar e assistir a vários resultados no mesmo player. A prévia guarda a ordem por destino na aba. A atualização está no domínio. [Evidências da Fase 14](fase_14_cinema.md)

**26/11/2026. Fase 13.** O Cinema reúne pedido, fila, reprodução e continuação na mesma página. O criador pode iniciar o próximo take a partir do último quadro ou do quadro exibido. A atualização está no domínio. [Evidências da Fase 13](fase_13_cinema.md)

**25/11/2026. Fase 12.** **Abrir plano no Cinema** leva o plano salvo da Câmera 3D ao formulário de vídeo. A abertura e o encerramento acompanham o pedido ao Codex como direção textual, com prévia dos valores e escolha do movimento no formulário. A atualização está no domínio do ARTIFEX. [Evidências da Fase 12](fase_12.md)

**25/11/2026. Segunda implantação, Fase 11.** A estrutura da cena ganhou **Câmera 3D**, com abertura, encerramento, prévia ao longo do plano e salvamento no histórico. Os planos entram no ZIP portátil e podem ser consultados pelo Codex no projeto autorizado. [Evidências da Fase 11](fase_11.md)

**25/11/2026. Fechamento da primeira implantação.** Modelos e Cinema mostram origem e termos dos modelos e LoRAs. As evidências registram o que tem licença publicada e o que precisa de confirmação do titular. Os SBOMs e os testes de restauração foram atualizados. [Evidências da Fase 10](fase_10.md)

**25/11/2026. Fase 09 do Cinema.** O seletor, a API e a fila usam as entradas de referência confirmadas pelo ComfyUI. O H3 Base mantém o zoom guiado e os adaptadores Pika vinculados exibem a identificação do SHA-256 conferido. [Evidências da fase](fase_09.md)

**25/11/2026. Fase 08 do ARTIFEX web.** Entraram no domínio a recuperação da sessão do Maestro sem fechar a aba de criação, a restauração de ZIP com reversão após falha e as dependências atualizadas da API e do gateway. O ensaio de Íris concluiu no Pika Flex e o arquivo confere com o catálogo. [Evidências da Fase 08](fase_08.md)

**25/11/2026. Fase 07 do ARTIFEX web.** O domínio Pemara serve a tela de login do Maestro e protege a API e as mídias pela sessão do Maestro. A RTX 5090 e os workers continuam na máquina de produção. O ZIP portátil copia e restaura projetos com verificação de integridade. [ARTIFEX web](https://artifex.pemaratech.com.br/) · [Evidências da Fase 07](fase_07_web.md)

**25/11/2026. Fase 06 do Codex e MCP.** A conversa isola o contexto por projeto. **Continuação e edição** permite pedir e reabrir rascunhos de plano ou revisão. O ARTIFEX recupera o resultado registrado quando a conversa cai ou a API reinicia. O App Server instalado confirmou a sessão e as 13 ferramentas. [Evidências da fase](fase_06.md) · [Próxima fase de engenharia](../prompts/FASE_07_DESKTOP.md)

**24/11/2026. Projetos com arquivamento no G: e exclusão definitiva.** A lista permite arquivar em ZIP verificado, restaurar em **Arquivados** e apagar os dados gerenciados do projeto após confirmação pelo nome. A jornada passou no Edge entre E: e G: e na sessão principal. [Evidências](projetos_armazenamento_20261124.md) · [Abrir Projetos](http://127.0.0.1:5180/#projetos)

**24/11/2026. Musica e geração avulsa na Home.** Imago entregou uma imagem Qwen de 1280 × 720. Cinema gerou por texto um vídeo FastH3 de 124 quadros a 24 fps, reproduzido até o fim no Edge. Ambos entraram na Galeria avulsa sem criar projeto na lista do usuário. Em Musica, Qwen dirigiu os instrumentais de 12 segundos *Ferro e Fogo* (Heavy Metal, YuE2) e *Na Contramão* (Punk Rock, ACE-Step). Os quatro perfis responderam nos dois seletores. O primeiro pedido de Punk Rock parou na composição. A nova tentativa autorizada entregou o WAV. A audição artística permanece com o proprietário. [Recibos, medições e hashes](musica_e_criacoes_avulsas_20261124.json) · [Galeria avulsa](galeria_avulsa_20261124.png) · [Interface de Musica](musica_perfis_20261124.png)

**24/11/2026. Sonus com o fluxo de voz do Maestro.** Drama 3 gera narração e clonagem por referência. Seed-VC troca a voz de um vídeo ou áudio com prévia sincronizada. Os testes locais geraram WAVs nos dois motores. [Evidências](sonus_drama3_seedvc.md) · [Demonstração](http://127.0.0.1:5180/#sonus/d48d1315-5d67-422c-8243-85f86f3400fe)

**24/11/2026. Piloto da Fase 05.** A estreia do Sonus validou narração pt-BR, player, forma de onda, revogação de consentimento e sincronização por quadro na faixa de voz da montagem. [Evidências do piloto](fase_05.md) · [Escopo da Fase 06](../prompts/FASE_06_CODEX_MCP.md)

**24/11/2026. Imago com seleção de motor e prévia durante a geração.** O ComfyUI validou os 16 perfis de motor, orientação e resolução. Na sessão principal, Qwen-Image 2.1 entregou um PNG horizontal de 3840 × 2160 e MiniMax H3 Image entregou um PNG vertical de 1080 × 1920. O painel mostrou a imagem parcial do Qwen a 10%, no passo 4 de 40. O Cinema voltou ao estado `LOCAL_VIDEO_READY` após a liberação de VRAM. [Recibos dos dois renders](imago_motores_progresso_20261124.json) · [Captura do painel](imago_previa_em_formacao_20261124.png)

**24/11/2026. Cinema editado pelo Codex real e Imago disponível na sessão principal.** No Edge, o pedido enviado ao App Server pela aba Continuação e edição retirou a abertura fixa e criou a revisão 5 da ceramista. A revisão 4 continua acessível. A prévia de 100 quadros foi exportada com áudio e reproduzida até o fim. A avaliação artística aguarda o proprietário. O perfil H3 Image está disponível na sessão 5180, com o runtime dedicado em 8196. O checkpoint de implementação `2c22446` passou em 62 testes da API e 14 do Edge em cópia limpa. [Recibo de validação](fase_04_codex_real_20261124.json) · [Prévia da revisão 5](http://127.0.0.1:5180/v1/projects/6c3ff403-cc77-471a-849e-1ec9e9eafc02/timeline/exports/8fd2d71c-2712-4c33-91aa-8ee84b12dc9e/media)

**24/11/2026. Fase 04 implementada e validada localmente.** Cinema tem versões de takes, comparação de vídeo, personagens e marcações. A timeline grava cortes e recupera revisões. O teste com App Server simulado aplicou um corte e exportou um MP4 real com áudio. [Evidências](fase_04.md)

**24/11/2026. Fase 03 concluída com teste real.** Um pedido em Imago passou pelo Codex, pelo MCP do ARTIFEX e pela fila do ComfyUI dedicado. O job entregou uma imagem H3 de 2560 × 1440 na Biblioteca, com recibo, SHA-256 e workflow conferidos. [Evidências](fase_03.md)

A próxima etapa do roadmap é a [Fase 04](../prompts/FASE_04_CINEMA.md), que cobre Cinema, a timeline e o fluxo de continuação e edição.

**24/11/2026. Fase 02 concluída.** Projetos, episódios, cenas, takes e mídia persistem no SQLite e na raiz de arquivos do ARTIFEX. Projetos e Biblioteca estão acessíveis na Home. O histórico guarda as revisões e o backup copia os originais com SHA-256 verificado. Os 43 testes passaram. [Evidências e capturas](fase_02.md)

A próxima etapa é a [Fase 03](../prompts/FASE_03_MOTORES.md), com qualificação de motores e o primeiro fluxo de geração pelo ComfyUI.

**24/11/2026. Fase 01 concluída.** A Home envia pedidos em texto pelo Codex App Server e acompanha a resposta, o cancelamento e a reconexão. A sessão local está em `5178`, com API em `8016` e ponte habilitada pelo host. Os 31 testes passaram. A [evidência da fase](fase_01.md) registra o teste no Codex instalado, o fluxo completo com fixture e as capturas.

A próxima etapa é a [Fase 02](../prompts/FASE_02_DADOS_API.md), com persistência de projetos, episódios, cenas, takes e biblioteca.

**24/11/2026. Fase 00 concluída.** O Codex assumiu a implementação do ARTIFEX. A Home de desenvolvimento roda na porta `5178`, com API na `8016`. Build, lint e 17 testes passaram. Os checkpoints e as capturas estão na [evidência da fase](fase_00.md).

O fluxo principal é conversa em linguagem natural com o Codex. O Codex aciona as ferramentas do ARTIFEX para criar com ComfyUI ou editar o projeto na aba Continuação e edição. O [roadmap](../docs/13_ROADMAP_E_TAREFAS.md) antecipa a ponte com App Server para a [Fase 01](../prompts/FASE_01_HOME.md).

## Estúdio de produção por cena

Cópia de mídia avulsa, ficha de personagem ligada ao Cinema, comparação, referência extraída de um quadro e montagem técnica exercitadas na sessão principal e na base de teste. [Resultados e limites do ensaio](producao_nilo_20261124.md).
