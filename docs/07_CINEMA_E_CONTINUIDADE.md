# 07 — Cinema, direção, takes e continuidade

## Produção dentro da cena

Em Estrutura, selecione uma cena para abrir elenco, takes e versões já filtrados. Pela ficha do personagem, use uma referência como primeiro quadro. Registre o vídeo do projeto como versão do take. O comparador usa dois players e posição sincronizada. Para H3 Base com uma âncora, o comando de variação reaproveita a referência. Em **Continuar deste quadro**, informe o índice, veja o PNG extraído e abra o Cinema. O recebimento ou a verificação técnica de um take mantém a revisão artística pendente. A aprovação vincula a decisão ao SHA-256 da versão. A montagem aceita a versão aprovada.

## Cinema e Imago avulsos na Home

Cinema e Imago abrem em telas próprias. No Cinema, modos e perfis vêm de `/v1/cinema/options`. H3 Base e Pika oferecem texto, primeiro quadro, primeiro e último quadros e referência. Omni usa imagens de referência. FastH3 V2 usa texto. A galeria conserva as criações avulsas.

Os pedidos passam pelo Codex App Server com o perfil autorizado. Para preservar as chaves de mídia e a fila existentes, o backend mantém uma coleção interna de criações avulsas fora da lista de projetos. A primeira geração cria a coleção de forma idempotente. As âncoras também estão disponíveis diretamente no Cinema avulso.

## Gerar, assistir e continuar no Cinema

Escreva o pedido, confira o destino em **Salvar em**, declare o tipo de produção e clique em **Gerar vídeo**. **Resultados** acompanha a fila e mostra os vídeos do destino escolhido. Em telas estreitas, **Ver resultados** leva até a lista na mesma página. Motor, direção da câmera, qualidade e orientação ficam em **Opções de vídeo**.

Em um vídeo concluído, use **Continuar do último quadro**. Para outro ponto, pause ou avance o player e use **Usar quadro exibido**. O quadro entra como **Âncora inicial** no pedido do próximo take. O Cinema mantém o motor selecionado quando ele aceita a âncora. Quando a entrada é incompatível, o seletor **Motor para continuar** mostra as opções disponíveis. O próximo render começa quando você confirma **Gerar vídeo**. [Referência de fluxo do Google Flow](https://support.google.com/flow/answer/16935718)

Para conferir a passagem entre takes, use **Adicionar à sequência** nos resultados que quer assistir. Em **Prévia da sequência**, as setas mudam a ordem e **Reproduzir sequência** toca os clipes em ordem no mesmo player. O rascunho é mantido na aba ao recarregar, com uma ordem por destino. A prévia usa os arquivos existentes. Para salvar e exportar uma montagem do projeto, use **Continuação e edição**.

## Jornada

`Projeto → Episódio → Roteiro → Personagens/Cenários → Cenas → Storyboard → Takes → Revisões → Montagem → Exportação`.

**Na Home:** clicar Cinema abre criação rápida. **Dentro do projeto:** clicar Nova cena ou Novo take. Não obrigar usuário a preencher bíblia inteira para fazer vídeo avulso; oferecer continuação guiada quando projeto cresce.

## Continuação e edição

O usuário abre a montagem no projeto e pede a mudança ao Codex em linguagem natural. A conversa recebe a revisão da timeline, a cena ou o trecho selecionado e as versões de takes que estão na montagem. O Codex aplica cortes, ordem ou ajustes nas faixas por ferramentas tipadas e apresenta a revisão criada para prévia. Quando faltar um take para continuar a cena, o fluxo consulta as referências aprovadas e envia a geração ao ComfyUI pela fila do ARTIFEX, conforme a autorização do pedido. O retorno fica vinculado ao take e ao pedido que o originou.

## Corrigir mancha no fundo

A análise começa quando um vídeo entra na montagem ou quando uma montagem ativa com vídeos existentes é aberta. O worker usa os próprios quadros do take e, quando disponíveis, as referências já vinculadas à origem. O alinhamento acompanha translação, rotação e variação de escala. A máscara depende da concordância entre as referências e da visibilidade do fundo. A correção usa o brilho dessa região em quadros sucessivos. [Rastreamento e alinhamento](https://docs.opencv.org/4.x/dc/d6b/group__video__track.html)

O compositor trabalha com a geometria e a cadência nativas de MP4 H.264 progressivo de 8 bits, com cadência constante, dimensões pares e timecode que o worker consegue preservar. A duração sai da fonte. O worker usa FFmpeg e NVENC na sessão Windows, copia as faixas de áudio e verifica tempo, geometria e hashes antes de registrar cada mídia.

Uma correção verificada entra automaticamente em uma nova revisão recuperável. **Continuação e edição → Corrigir mancha no fundo** abre o original e o resultado. A revisão guarda as posições e os pontos de entrada e saída dos clipes. A versão automática de um take vinculado fica pendente de revisão humana. Em regiões sem evidência suficiente, o job registra o resultado da análise e a montagem conserva a fonte. Restaurações de revisão são respeitadas pelo worker. [Regressão do fluxo automático](../services/api/tests/test_automatic_background.py)

**Avançado · correção manual** continua disponível para comparar candidatos anteriores do perfil de câmera fixa em 1088 × 608. [Fluxo manual](../services/api/tests/test_background_repair.py)

## Cena e take

- Cena: objetivo dramático, ação em continuidade, local, horário, estilo e elenco.
- Take: uma proposta com prompt, duração nativa, motor, referências, enquadramento, plano de movimento, seed, parâmetros e LoRAs.
- Versões: take_01_v01, v02..., cada arquivo com hash e metadados imutáveis; novo arquivo não substitui aprovado.
- Rejeitar/Refazer: botão “Refazer este take” com diferenças solicitadas; mudanças seletivas preservam referências originais.
- Comparar: 2 takes lado a lado sincronizados por timecode, zoom, marcador de defeitos.
- Reusar: “Usar último quadro como referência” quando o motor oferece suporte; armazenar resultado e contrato de continuidade.

## Direção de câmera e estilo

Em **Estrutura → Câmera 3D**, salve os enquadramentos e clique em **Abrir plano no Cinema**. O Cinema preenche o projeto, o pedido com a direção da cena e a orientação inicial. Em **Opções de vídeo → Direção textual de câmera**, o plano salvo vem selecionado e você pode conferir os valores de abertura e encerramento que acompanharão o pedido ao Codex. Escolha **Livre** para retirar a direção ou outro movimento do catálogo. O plano fica disponível quando o destino é o projeto de origem e o modo usa direção textual.

Para o **Zoom do plano salvo**, mantenha ângulo, elevação, distância e ponto de mira iguais na abertura e no encerramento. Ajuste a distância focal final para 1,25 vezes a inicial, por exemplo 40 mm e 50 mm. Salve, abra o plano no Cinema e selecione **Animar uma âncora**, **Animação**, **MiniMax H3 Base**, **Draft** e **Horizontal**. Escolha a imagem inicial e abra **Enquadramento final → Zoom do plano salvo** para conferir as guias.

O Cinema usa a âncora para a abertura e um recorte central para o encerramento. O H3 gera o movimento entre as guias. A fila valida o plano salvo da cena e guarda a cópia usada no pedido. O recibo reúne o plano, o SHA-256 da âncora e as coordenadas do recorte final. Se o plano mudar antes da admissão, reabra a cena no Cinema.

No Cinema, selecione **MiniMax H3 Base → Animar uma âncora → Enquadramento final → Zoom central de 1,25×**. As duas prévias mostram a abertura e o recorte solicitado para o encerramento. O worker adapta a imagem ao quadro de saída com `ImageScale`, calcula um recorte central com `ImageCropV2` e liga as duas imagens às entradas `first_frame` e `last_frame` do H3. O modelo gera a transição. Este perfil controla o enquadramento pelas extremidades. Trajetórias 3D, paralaxe e distância focal em milímetros continuam fora do escopo qualificado. [Teste de geração e medição](../evidence/cinema_zoom_central.md)

Modelo sem API de câmera 3D controlável? Exibir “Direção textual de câmera” em vez de simular controle mecânico. Quando um node de depth/pose/3D existe e está qualificado, habilitar botão “Controle estrutural”. Assuntos repetidos e física são hipóteses generativas, não garantias do modelo.

## Continuação com câmera fixa

Use este modo quando a câmera e a luz do cenário permanecem fixas e a ação está limitada a uma área. O quadro de abertura define a geometria e os elementos protegidos. O quadro final indica a pose desejada. A máscara revisada cobre o deslocamento completo da personagem, incluindo cabelo, oclusões e sombras móveis. Na escala do quadro de abertura, preto conserva o cenário, branco recebe a imagem do H3 e cinza suaviza a borda.

1. Alinhe as duas âncoras no mesmo enquadramento. Se o movimento ocupar uma área pequena, use o mesmo recorte nas duas âncoras e gere essa região com mais pixels no H3 FL2VA. O recorte precisa conter a área móvel inteira e manter suas proporções. Preserve as referências de identidade que deram origem às âncoras.
2. O worker usa `compose_locked_take` para recolocar a região com Lanczos e compor cada quadro sobre a abertura. Nos pixels com máscara zero, a composição usa somente o quadro de abertura. A exportação usa NVENC, verifica a duração pelo timecode de todos os quadros e copia as faixas de áudio presentes. O arquivo novo tem recibo próprio, com hashes do take H3, do cenário, da máscara e do resultado.
3. Na integração com o job de geração, o worker recebe os ativos por ID no mesmo projeto e grava o MP4 composto como nova versão do take. A revisão humana confere rosto, pele e bordas da máscara principalmente durante o movimento. O mesmo modo requer outro enquadramento ou outro tratamento quando a ação atravessa uma região que precisava ficar fixa.

O compositor local foi validado com um plano live action da ceramista. A aba Vídeo aciona o modo de câmera fixa pela fila local, com duas imagens alinhadas do mesmo projeto. [Implementação do worker](../services/worker/cinema_continuity.py) · [Evidência da integração](../evidence/h3_video_cinema_integrado_20261124.md)

### Controle automático antes da prévia

O plano deriva a região da ação, a máscara e amostras de fundo a partir dos quadros aprovados. O worker chama `finish_h3_take` após a geração e examina o vídeo composto quadro a quadro. O perfil de câmera fixa gera vídeo mudo a 24 fps e aceita para revisão um take do projeto em MP4 H.264, com até 124 quadros, 1088 × 608 e esse mesmo FPS.

- **Pausa acima de um segundo.** A primeira medição procura quase imobilidade. Uma segunda medição, em partes da região de ação e janelas de meio segundo, distingue deslocamento lento e progressivo de congelamento. O worker preserva o movimento lento e marca os intervalos inconclusivos. Em um take mudo com emenda segura, encurta a pausa confirmada para cerca de meio segundo e verifica o arquivo exportado. Um take inteiramente parado, uma emenda visível ou um corte que afetaria a faixa original pede nova geração.
- **Ritmo escolhido no pedido.** A ação contínua é o padrão. Em **Avançado → Ritmo da cena**, é possível pedir que pausas planejadas sejam preservadas. O worker continua conferindo a luz, a cor e a sobreposição de poses e registra as pausas preservadas.
- **Luz ou cor fora da referência.** O worker compara a luminosidade e a cor de cada amostra com a abertura. Um desvio sustentado e consistente recusa o candidato. Se a estrutura da amostra variar durante o desvio, o intervalo recebe uma marca de incerteza. O pedido ao H3 descreve em linguagem natural a região afetada, inclusive quando surge uma claridade localizada em uma área mais escura que a referência. O recibo guarda a medida, a caixa e os quadros da amostra.
- **Sobreposição de poses.** A conferência procura um intervalo sustentado parecido com a fusão entre as poses de abertura e de encerramento. A correção pede movimento físico contínuo com uma pose por quadro. Se a falha aparecer em uma versão encurtada, o worker traduz os intervalos para os tempos do take original antes de pedir o retake.
- **Fila de geração.** O adaptador grava o pedido de correção e enfileira até um retake quando o pedido original o autoriza. Reutiliza as referências e o perfil H3 de vídeo. O job aguarda em `WAITING_FOR_RESOURCES` quando o runtime está indisponível. A nova versão passa pelo mesmo controle. Se também falhar, o app mantém o diagnóstico e a correção proposta com a prévia retida. A saída que passa pelo controle fica disponível para revisão humana.

O corte, as amostras de cor e a comparação de poses são locais. A máscara acompanha o contorno da área que muda entre as âncoras. Julgamentos de direção sobre o sentido de uma pausa ou de uma mudança de iluminação seguem o contrato Gemini Decision 1 quando o uso de mídia estiver autorizado. [Worker de revisão](../services/worker/cinema_review.py)

### Quadro intermediário e proteção do cenário

No vídeo de câmera fixa, **Avançado → Quadro intermediário (experimental)** aceita uma terceira imagem alinhada do mesmo projeto. A posição usa os quadros 1 a 122 de um take nativo de 124 quadros a 24 fps. Com a opção autorizada, o worker verifica o perfil H3 Ref2VA local e usa os nós nativos Add Guide para condicionar a abertura no quadro 0, a pose intermediária na posição indicada e o fim no quadro 123. Se o pedido traz um take existente, o Cinema o examina antes e usa o perfil guiado para a tentativa adicional autorizada caso o take seja recusado. [Perfil H3 do Cinema](../services/api/app/generation/cinema_profile.py) · [Documentação H3 Multiframe](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-multiframe)

O worker identifica porções de fundo estável nas três referências e confere se elas permanecem visíveis em cada quadro. Nas porções que passam nessa checagem, recompõe os pixels usando a abertura. Porções ocluídas pela pessoa seguem a máscara da ação. A proteção é conservadora e depende de câmera fixa e fundo alinhado. O recibo guarda o hash da máscara de fundo, a cobertura observada e a posição do quadro-guia. O resultado composto passa pelo controle de ritmo, luz, cor e pose antes da revisão humana. A geração guiada também é recusada quando a geometria da região de ação diverge fortemente da abertura nos primeiros quadros. [Composição por quadro](../services/worker/cinema_background.py) · [Controle da abertura](../services/worker/cinema_review.py)

## Combate realista

Para cenas de golpes com peso/impacto:
1. Ação em 3–5 fases: preparação, aceleração, contato visível, reação/deslocamento, recuperação.
2. Regras: apoio de pés, gravidade, massa aparente, continuidade de geografia, número de atacantes, foco de câmera.
3. Preferir animação de referência/pose/depth quando motor suportar. Verificar oclusão/contato e marcar "possível contato 2D" em vez de "contato físico provado".
4. Curvas de velocidade e som podem melhorar percepção de peso, mas não corrigem física inexistente.
5. Job experimental em take curto, revisão antes de múltiplos renders.

## Aprovação e navegação

- Cada cena apresenta uma miniatura de take aprovado, variantes expandidas sob clique.
- Histórico de versões com thumb, status, data, modelo, tempo de GPU, anotações e relatório opcional.
- “Aprovar take” exige revisão humana e hash do arquivo. A sugestão de análise nunca aprova silenciosamente.
- Arrastar take aprovado para timeline; referências e áudio permanecem ligadas ao projeto.

## Exemplo de teste

Projeto “Yu Yu Hakusho” (nome de estudo), 1 episódio, 2 cenas, 3 takes, um personagem cadastrado por imagens fornecidas e consentidas, 1 música, 2 SFX; mudar um take não altera os outros, reabrir app mantém tudo. Ao publicar conteúdo baseado em propriedade intelectual existente, usuário precisa avaliar direitos aplicáveis.

## Ensaio de movimento com duas pessoas

No Cinema, o perfil **MiniMax H3 Ref2VA · Coreografia** recebe quatro imagens distintas do mesmo destino. Preparação abre o take no quadro 0, recuperação encerra no 123 e o diretor marca os quadros intermediários de contato e separação. Use o mesmo enquadramento e a mesma orientação nas quatro imagens. O ARTIFEX encadeia quatro nós nativos MiniMaxH3AddGuide na ordem escolhida. O recibo registra as mídias, os tempos, o modelo, a seed e o hash do workflow.

**Preparar ensaio de movimento** estima os esqueletos dos dois intérpretes e interpola suas poses. Na revisão de cada versão, **Direção e análise do movimento** sincroniza o ensaio, o vídeo e as poses medidas. A análise usa a CPU local, amostra o vídeo a cada três quadros e permite investigar intervalos de extensão sustentada. O deslocamento horizontal é relativo à imagem e inclui o movimento da câmera. Oclusões, inversão de posição e desfoque podem comprometer a identificação dos atores. O marcador de adereço é manual. A decisão artística continua com o diretor.

Para habilitar a medição, configure no ambiente do servidor os pesos locais YOLOX L ONNX em ARTIFEX_PERSON_ONNX e DWPose 384 batch 5 TorchScript em ARTIFEX_POSE_TORCHSCRIPT e disponibilize OpenCV, NumPy, ONNX Runtime e PyTorch no Python da API. A falta dos pesos retorna indisponibilidade na revisão. O endpoint de revisão aceita imagens e vídeos MP4 de até 12 segundos, limitados a 300 quadros.
O operador também pode definir essas duas chaves com caminhos absolutos em motion-models.json na raiz de dados da sessão. As variáveis de ambiente têm precedência.

## Estado do take no Cinema

O Cinema registra a mídia depois de conferir o histórico do prompt e validar o arquivo do motor. Pode haver um intervalo entre a saída da fila do ComfyUI e a leitura do histórico. Nesse intervalo, o worker consulta novamente o mesmo prompt. A primeira ausência observada inicia uma janela de 120 segundos. Uma consulta que falha por perda de conexão mantém o pedido pendente de confirmação. O worker só registra execução incerta depois de voltar a consultar o motor e confirmar que o prompt continua ausente ao fim da janela.

## Enquadramento da exportação

Em **Projetos → Continuação e edição → Prévia e exportação da revisão**, o MP4 usa as dimensões da montagem. O exportador dimensiona cada clipe com Lanczos considerando a proporção de exibição. Para diferenças de até 1%, ele preenche o quadro e recorta o pequeno excedente de forma centralizada. Assim, um take H3 de 1088 × 608 ocupa todo o quadro Full HD. Quando as proporções diferem mais, o exportador mantém a imagem inteira e centraliza as barras no eixo necessário. A prévia da emenda usa a mesma regra de enquadramento.

O tipo de produção **Live action** ou **Mista** seleciona o codificador H.264 NVENC para a exportação. O recibo informa o codificador em `videoEncoder`. Uma nova exportação da mesma revisão recebe seu próprio arquivo e preserva a montagem e as exportações anteriores.

## Corte por oclusão

Na revisão atual de **Projetos → Continuação e edição**, escolha dois vídeos contíguos da mesma faixa no seletor **Par de takes**. **Sugerir corte** examina até dois segundos no final aparado de A e no início aparado de B. Por exemplo, uma coluna clara pode cobrir o primeiro plano pela direita e revelar o segundo no mesmo sentido.

O FFmpeg decodifica a sequência local com os tempos de apresentação da fonte. O OpenCV reduz cada quadro a uma grade de 12 × 8 regiões. O analisador mede quando faixas sucessivas passam a ter a cor da superfície que cobre a cena. Ele procura uma borda horizontal ou vertical que progrida por pelo menos três instantes e compara o sentido, a velocidade e a cor nos dois takes. Aceita até 240 quadros por janela. A cobertura exibida é a porcentagem estimada da grade próxima à cor de cobertura. O cálculo dispensa IA, rede e GPU.

A primeira versão favorece superfícies relativamente uniformes que ocupam ao menos 82% da imagem. Oclusões parciais, muito texturizadas, diagonais ou rápidas podem passar despercebidas. Um cenário com mudança semelhante também pode produzir uma sugestão indevida. Quando os sinais são incompatíveis, o painel mostra **Nenhuma oclusão compatível neste par**.

A prévia reproduz até um segundo de cada lado da emenda, incluindo o áudio e o volume desses dois clipes. Ela usa a grade de edição de 24 fps e exclui as faixas separadas de voz, música e efeitos. Ajuste **Último quadro de A** e **Primeiro quadro de B** para comparar. **Aplicar em nova revisão** apara A e B e posiciona B logo após A. Os demais clipes mantêm suas posições absolutas, o que pode abrir um intervalo depois de B. É possível restaurar a revisão anterior. A análise de fala, intenção narrativa e aprovação artística cabe ao editor.

## Montagem por sequência e filme inteiro

Em **Projetos → Continuação e edição → Montagem do filme**, escolha a revisão da montagem que contém uma sequência, dê um nome e clique em **Adicionar revisão ao filme**. Para começar outro trecho, use **Abrir montagem inicial para nova sequência**. O editor abre uma nova revisão de trabalho e preserva os cortes já guardados.

**Editar** abre uma cópia da revisão daquela sequência no editor. Depois do ajuste, **Usar revisão … em …** substitui só a versão escolhida daquela sequência no filme. **Subir** e **Descer** definem a ordem das sequências. Retirar uma sequência da lista preserva a revisão na montagem. Cada alteração cria uma revisão do filme. Pedidos de exportação já enviados usam a ordem e os cortes que estavam selecionados no envio.

Cada sequência comporta até 40 clipes e dez minutos a 24 fps. O filme aceita até 180 sequências, sujeitas ao espaço disponível. O piloto pelo domínio cobriu três sequências e 10 min 24 s. Escolha o tipo de produção e clique em **Exportar filme inteiro**. Live action e produção mista usam Lanczos e NVENC. As sequências seguem a geometria da montagem do projeto. O som de cada trecho é mixado em estéreo a 48 kHz. Trechos mudos recebem silêncio da duração correspondente.

**Interromper exportação do filme** guarda as sequências concluídas. **Retomar exportação do filme** confere os arquivos por SHA-256 e continua o mesmo pedido. Se o worker reiniciar durante um render, ele recoloca o pedido na fila. Uma pausa solicitada permanece pausada. Uma sequência interrompida no meio recomeça no seu início. O worker junta os trechos com cópia do vídeo e codifica o áudio final uma vez. O MP4 aparece para reprodução e download no painel. Os checkpoints e o filme acompanham o ZIP do projeto.
