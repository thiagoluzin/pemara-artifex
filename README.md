# PEMARA ARTIFEX

Estúdio criativo para Windows com **Cinema**, **Imago**, **Sonus**, **Forma**, **Projetos** e **Codex**. O usuário descreve o que quer em linguagem natural. O Codex recebe o pedido pelo App Server e usa as ferramentas do ARTIFEX para acionar os motores qualificados, incluindo o ComfyUI. Na aba **Continuação e edição**, a conversa usa a montagem aberta e o Codex aplica edições em novas revisões. Preferências técnicas ficam em **Avançado**.

A Fase 02 permite salvar projetos, episódios, cenas e takes. Abra **Projetos** para criar e organizar a estrutura. A **Biblioteca** importa mídia local e mostra prévia e SHA-256. Em **Histórico e backup**, é possível consultar as revisões e salvar uma cópia verificada do projeto. A Home também oferece a conversa em texto com o Codex. O [roadmap](docs/13_ROADMAP_E_TAREFAS.md) acompanha o avanço da geração de mídia.

Em **Imago → Imagem**, escolha **MiniMax H3 Image** ou **Qwen-Image 2.1**, a orientação e a resolução. A tela informa a matriz de geração e as dimensões do PNG de saída. H3 gera em 2560 × 1440 e Qwen em 2048 × 1152, com os eixos invertidos na vertical. As saídas são 720p, 1080p, 2K (QHD) e 4K (UHD). O perfil aplica Lanczos quando as dimensões diferem. Autorize uma imagem, escolha o projeto e envie o pedido ao Codex. Acompanhe a etapa, o percentual e a imagem parcial no pedido ou em **Projetos → Gerações**. A biblioteca recebe o PNG verificado.

Em **Vídeo**, autorize a geração local e escolha dois quadros 16:9 do mesmo plano de câmera fixa. O Cinema deriva a máscara e a região a verificar. Antes de exibir a prévia, corta pausas quando a emenda é segura ou enfileira uma nova tentativa para corrigir luz, cor e sobreposição de poses. Também aceita um take mudo do mesmo perfil já importado no projeto. [Revisão automática no Cinema](docs/07_CINEMA_E_CONTINUIDADE.md#controle-automático-antes-da-prévia)

## Desenvolvimento no Windows

Use PowerShell 7, Node/npm e Python 3.11+. Para preparar uma instalação local, `npm --prefix apps/web ci` instala as dependências do frontend e `python -m pip install -r services/api/requirements-dev.txt` prepara a API e os testes. Os testes de navegador usam o Microsoft Edge já instalado.

```powershell
.\scripts\dev_start.ps1
```

A conversa pode ser ativada pelo host com `.\scripts\dev_start.ps1 -EnableCodex`. A API usa a sessão ChatGPT do Codex instalado. Cada clique em **Enviar ao Codex** pode consumir a cota da conta. O painel mostra a conexão do Codex e a disponibilidade dos motores em campos distintos.

Para gerar, use o iniciador do ComfyUI dedicado na porta `8196` e passe a raiz ao ARTIFEX com `.\scripts\dev_start.ps1 -EnableCodex -ComfyRoot '<raiz do ComfyUI do ARTIFEX>'`. O worker usa a mesma raiz de dados da API. O catálogo verifica a instalação dedicada antes de oferecer o perfil H3 Image de 2560 × 1440.

Acrescente `-EnableCinema` para iniciar o H3 de vídeo na porta `8197` com as dependências H3 qualificadas da mesma raiz. A opção `-ComfyVideoPort` permite usar outra porta dedicada. A fila local admite uma geração por vez conforme o estado da GPU e das instâncias do ARTIFEX.

Os dados ficam em `storage/data` por padrão. Use `-DataRoot` ao iniciar para escolher uma raiz separada. A aplicação cria seu próprio `artifex.sqlite` e grava as mídias e os backups dentro da raiz. A importação de áudio e vídeo usa FFmpeg e ffprobe instalados no `PATH`.

A Home usa `http://127.0.0.1:5173` e a API usa `http://127.0.0.1:8000`. Caso essas portas estejam ocupadas, passe outro par, por exemplo `-ApiPort 8016 -WebPort 5178`. O script verifica os serviços antes de anunciar que a sessão está pronta. Os logs ficam em `storage/dev/`.

Para encerrar a sessão gerenciada, execute `.\scripts\dev_stop.ps1`. O script confere a identidade de cada processo registrado no início da sessão. Reinicie a sessão para recarregar código Python. O frontend atualiza durante o desenvolvimento.

## Verificação

```powershell
npm run lint
npm run typecheck
npm run build
npm test
python -m ruff check services/api tests
python scripts/validar_blueprint.py
```

Com a sessão de desenvolvimento ativa, use as portas efetivas ao executar os testes da Home.

```powershell
$env:ARTIFEX_HOME_TEST_PORT = '5173'
npm run test:home
```

Com a sessão habilitada e autenticada, defina `ARTIFEX_EXPECT_CODEX=1` para exigir prontidão do App Server no teste da Home. Os testes de envio e cancelamento usam fixtures locais.

`npm run test:workspace` executa a jornada de criação, edição, upload e backup no Edge. Defina `ARTIFEX_WORKSPACE_TEST_PORT` com a porta da sessão iniciada com `-DataRoot` em uma raiz isolada para os registros de teste.

## Documentação

- [Produto e escopo](docs/01_PRODUTO_E_ESCOPO.md)
- [Arquitetura](docs/02_ARQUITETURA.md)
- [Experiência e design](docs/03_UX_E_DESIGN_SYSTEM.md)
- [Codex, MCP e ComfyUI](docs/09_CODEX_MCP.md)
- [Testes de aceite](docs/12_TESTES_ACEITE.md)
- [Progresso e evidências](evidence/progresso.md)
- [Prompt mestre original](ARTIFEX_PROMPT_MESTRE_INKLING_2.txt)

`docs/`, `contracts/` e `AGENTS.md` documentam o fluxo vigente. O kit original e seus checksums registram a especificação recebida.
