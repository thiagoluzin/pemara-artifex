# 17 — ARTIFEX web no domínio Pemara

## Entrada e recuperação do trabalho

No primeiro acesso, siga a orientação da página de login para usar a conta do Maestro. Na versão de 14/12/2026, o gateway deve oferecer `GET /draft-scope` antes de ativar o novo HTML. Após a troca de sessão a interface recarrega os dados do novo contexto. O texto anterior pode ficar inacessível. Se precisar iniciar outra sessão, copie primeiro a ideia ainda não enviada.

O navegador mantém rascunhos de criação e instruções de edição em armazenamento local, separados por sessão e destino. A manutenção da mesma sessão e a permissão de armazenamento são necessárias para recuperá-los após recarregar. A separação por chave não cifra o conteúdo. Limpar os dados locais do site também remove os rascunhos. Os arquivos anexados e os trabalhos já aceitos continuam no servidor. Autorizações de geração ficam fora do rascunho.

Abra [artifex.pemaratech.com.br](https://artifex.pemaratech.com.br/) no navegador. A tela de acesso do ARTIFEX usa a conta do Maestro. **Sair** encerra a sessão pelo Maestro. O estado do job continua na fila do computador com a RTX 5090 quando a aba é fechada.

Se a sessão expirar durante a criação, clique em **Entrar em nova aba**. Depois de entrar no Maestro, volte à aba do rascunho e clique em **Verificar acesso**. O ARTIFEX retoma as consultas. Para um pedido já enviado cujo resultado ficou sem confirmação, use **Consultar pedido**.

O túnel dedicado `artifex-web` leva as requisições HTTPS ao gateway em `127.0.0.1:5190`. O gateway serve o build React (`apps/web/dist`), renderiza a tela de acesso com o token CSRF emitido pelo Maestro em `127.0.0.1:9501`, valida o cookie de sessão antes de chamadas autenticadas — usando cache curto opcional em memória por `SHA-256` do cookie para `GET`/`HEAD` (`ARTIFEX_SESSION_CACHE_TTL`, padrão `5 s` via `scripts/start_studio.ps1`), com bypass nas escritas e invalidação imediata em `/logout` ou `401` — e encaminha `/v1/*` diretamente à API FastAPI configurada via `-UpstreamUrl`, `-BridgeOrigin` e `-BridgeToken` (mantendo o Vite local independente no desenvolvimento). O MCP e os motores continuam em loopback dedicado (`8196` para Imago e `8197` para Cinema).

Em **Projetos**, o botão **Baixar ZIP do projeto** copia o catálogo, as revisões e os originais com SHA-256. **Restaurar projeto de um ZIP** valida catálogo e originais em uma área temporária, publica o projeto quando o identificador está livre e desfaz a publicação dos novos arquivos se a operação falhar. As contas autorizadas pelo Maestro acessam o estúdio compartilhado na máquina de produção.

## Operação no computador de produção

Na preparação do host Windows, instale a API e o gateway em `storage/web/python` com as versões validadas. A sessão local usa esse Python para a API quando ele está disponível. Os workers conservam seus próprios ambientes.

```powershell
python -m venv storage/web/python
& storage/web/python/Scripts/python.exe -m pip install -r services/api/requirements.txt -c services/api/constraints-web-windows.txt
npm --prefix apps/web ci
npm --prefix apps/web run build
```

Com Maestro e os runtimes locais configurados (ou via variáveis `ARTIFEX_COMFYUI_ROOT`, `ARTIFEX_DATA_ROOT`, `ARTIFEX_DRAMA3_*`, `ARTIFEX_SEEDVC_*`, `ARTIFEX_FOLEY_*` e `ARTIFEX_TUNNEL_CONFIG`), `scripts/start_studio.ps1` sobe com um comando a instância ComfyUI dedicada do Imago, a API FastAPI, o Cinema (`-EnableCinema`), o worker de geração/timeline (incluindo Foley/SFX local via MMAudio), o gateway `:5190` apontando direto para a FastAPI (`-SessionCacheTtl 5`) e o túnel Cloudflare, enquanto `scripts/stop_studio.ps1` encerra apenas os processos registrados com posse comprovada sem tocar no Maestro (`9501` e `8188`). A tarefa agendada `Pemara ARTIFEX Web` registrada por `scripts/install_autostart.ps1` dispara `scripts/start_studio.ps1` automaticamente no logon do usuário Windows (aceita `-PrintOnly` para prévia segura dos argumentos). Em produção direta separada, `scripts/start_web.ps1 -TunnelConfig <configuração local do túnel artifex-web>` no PowerShell inicia o gateway e o túnel. A configuração e a credencial do túnel ficam na pasta privada do operador. O registro de sessão e os logs ficam em `storage/dev` e `storage/web` do ARTIFEX.

O acesso remoto depende do computador de produção ligado e dos serviços locais ativos. O gateway pode responder com a página de login mesmo quando um motor está indisponível. O catálogo e o worker confirmam a prontidão de cada motor.

[Roteamento DNS de túneis Cloudflare](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/routing-to-tunnel/dns/)
