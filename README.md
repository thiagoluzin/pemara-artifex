# PEMARA ARTIFEX

Estúdio de criação no navegador com processamento no computador de produção. Na Home, **Cinema** gera vídeos, **Imago** cria e edita imagens, **Sonus** cuida de voz e narração e **Musica** compõe e reproduz faixas. Abra a ferramenta para criar avulso ou escolha um projeto como destino. O Codex recebe os pedidos pelo App Server e aciona as ferramentas do ARTIFEX via MCP.

Para acessar de outro computador, abra o ARTIFEX no domínio Pemara com a conta do Maestro. Os workers e a RTX 5090 ficam na máquina de produção. [Abrir ARTIFEX web](https://artifex.pemaratech.com.br/) · [Operação no domínio](docs/17_WEB_DOMINIO.md)

**Primeira produção.** Em Imago, escolha motor, orientação e resolução. No Cinema, escolha motor, modo, âncoras, estilo e tipo de produção. O painel mostra o progresso do job e a prévia parcial quando o motor a fornece. A Galeria oferece **Adicionar a um projeto**. A cópia preserva o original.

**Dirigir uma cena.** Em Projetos, abra a cena em Estrutura para ver seus takes, personagens e versões. Selecione o personagem e a cena, preencha **Figurino da cena**, escolha até três imagens e clique em **Salvar ficha da cena**. O link **Abrir cena com … no Cinema** leva a direção, o figurino e as referências na ordem salva. Registre os vídeos produzidos como versões. Compare, prepare um quadro de partida, continue a ação e aprove a versão que deve entrar na montagem. A aba **Continuação e edição** reúne a timeline e a conversa contextual com o Codex.

**Esconder um corte.** Em **Continuação e edição → Corte por oclusão**, escolha um par de vídeos consecutivos e clique em **Sugerir corte**. A análise usa FFmpeg e OpenCV no computador de produção. Reproduza a emenda, ajuste os quadros e aplique em uma nova revisão. [Como funciona e limites](docs/07_CINEMA_E_CONTINUIDADE.md#corte-por-oclusão)

Consulte a [matriz Maestro e ARTIFEX](docs/15_MIGRACAO_MAESTRO.md), o [plano de implantação](docs/13_ROADMAP_E_TAREFAS.md) e o [teste de produção](docs/12_TESTES_ACEITE.md).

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
python scripts/consolidar_documentacao.py --check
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
- [Integrações da comunidade e montagem de exemplo](evidence/comunidade_integrada.md)
- [Progresso e evidências](evidence/progresso.md)
- [Documentação unificada](DOCUMENTACAO_UNIFICADA.md)

`docs/`, `contracts/` e `AGENTS.md` documentam o fluxo vigente. O kit original e seus checksums registram a especificação recebida.
