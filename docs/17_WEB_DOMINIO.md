# 17 — ARTIFEX web no domínio Pemara

Abra [artifex.pemaratech.com.br](https://artifex.pemaratech.com.br/) no navegador e entre com a conta do Maestro. **Sair** encerra a sessão pelo Maestro. O estado do job continua na fila do computador com a RTX 5090 quando a aba é fechada.

O túnel dedicado `artifex-web` leva as requisições HTTPS ao gateway em `127.0.0.1:5190`. O gateway serve o build React, encaminha login e logout ao Maestro em `127.0.0.1:9501` e verifica o cookie de sessão no Maestro antes de chamadas autenticadas. As APIs de produção passam pelo proxy local em `127.0.0.1:5180`. O token local da API fica no proxy de origem. O MCP e os motores continuam nas portas locais.

Em **Projetos**, o botão **Baixar ZIP do projeto** copia o catálogo, as revisões e os originais com SHA-256. **Restaurar projeto de um ZIP** valida o pacote em uma base temporária e recupera o mesmo identificador se ele estiver livre no destino.

## Operação no computador de produção

Com Maestro, sessão local do ARTIFEX e worker ativos, execute `npm run build`. `scripts/start_web.ps1 -TunnelConfig <configuração local do túnel artifex-web>` inicia o gateway e o túnel por identidade de processo. A configuração e a credencial do túnel ficam na pasta privada do operador. O registro de sessão e os logs ficam em `storage/web` do ARTIFEX.

O acesso remoto depende do computador de produção ligado e dos serviços locais ativos. O gateway pode responder com a página de login mesmo quando um motor está indisponível. O catálogo e o worker confirmam a prontidão de cada motor.

[Roteamento DNS de túneis Cloudflare](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/routing-to-tunnel/dns/)
