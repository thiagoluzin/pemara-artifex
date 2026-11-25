# Fase 07 — ARTIFEX no domínio Pemara

25/11/2026. O proprietário direcionou o ARTIFEX para uso de outros computadores por navegador. [ARTIFEX web](https://artifex.pemaratech.com.br/)

O túnel dedicado `artifex-web` publica apenas o gateway. A página de login vem do Maestro e a consulta de sessão usa o serviço original. O browser recebe os cookies do Maestro com as mesmas regras. A API, o MCP, os workers, as mídias e a RTX 5090 continuam no computador de produção.

| Verificação | Resultado |
| --- | --- |
| HTTPS no domínio | `/` redirecionou ao login. No Edge, a tela do Maestro e a folha de estilo responderam 200. O cookie CSRF chegou com `Secure`, `HttpOnly` e `SameSite=Strict`. |
| Proteção pública | `/v1/projects` retornou 401 sem sessão. `/v1/internal/artifex-mcp` retornou 404. |
| Regressão autenticada | O teste com o contrato do Maestro reproduziu login, validação a cada pedido, revogação, sessão isolada no cliente, bloqueio de origem cruzada e mídia com intervalo de bytes. |
| Preservação da produção | O restart da API preservou os workers, reabriu o projeto e conservou o ID do job de Íris, que aguardava recursos. O host confirmou uma RTX 5090. |
| ZIP portátil | O teste restaurou catálogo e mídia em uma base separada, comparou os bytes da origem, recusou o ZIP alterado e recusou duplicidade no destino. |
| Suíte da API | 114 testes passaram e um teste opcional do Sonus ficou fora da execução padrão. O build do frontend e os validadores da documentação passaram. |

O teste público verificou o caminho até a página de login e a rejeição anônima. A entrada com a credencial real permanece a cargo do proprietário. A recuperação automática no logon do Windows cobre o gateway e o túnel. A geração usa os serviços da sessão ARTIFEX no computador de produção.

Cloudflare e Google já resolveram o novo subdomínio. Na última consulta, o resolvedor do roteador local ainda respondeu `NXDOMAIN`. O teste de HTTPS no Edge usou o endereço retornado pelo DNS público e validou o certificado para o subdomínio.

[Operação no domínio](../docs/17_WEB_DOMINIO.md) · [Fase 07](../prompts/FASE_07_WEB.md)
