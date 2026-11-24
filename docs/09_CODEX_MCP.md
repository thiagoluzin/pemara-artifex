# 09 — Codex e MCP: agente de direção integrado

## Regra principal

O usuário aperta Gerar diretamente e a API cria o job. **Codex é um copiloto opcional**, não um elo obrigatório para toda requisição. Quando aberto, ele lê contexto de projeto/take e propõe roteiro, takes, correções, escolhas de modelo, organização e edição. **MCP conecta Codex às ferramentas do ARTIFEX; Codex App Server conecta o app ao próprio agente.**

**Atenção à versão:** a modalidade histórica “Codex como servidor MCP” foi retirada em 2026; integrar pelo **Codex App Server/SDK** atual e servir um MCP ARTIFEX ao agente. Não construir sobre CLI obsoleta.

## Diagrama

```text
ARTIFEX React --chat--> Agent Bridge (processo local, auth)
                               | App Server RPC stdio/JSON
                               v
                       Codex App Server
                               | MCP client
                               v
                       ARTIFEX MCP server (stdio ou local seguro)
                               | chamadas tipadas + checagem de autorização
                               v
                          ARTIFEX API
                          | -> projetos / jobs / assets / perfis
                          v
                          worker e modelos
```

## MCP ferramentas mínimas (Fase 06)

| Nome | Leitura/escrita | Observações |
|---|---|---|
| `artifex_list_projects` | leitura | Paginação, IDs, títulos, nenhum path físico |
| `artifex_get_project` | leitura | Síntese de contexto do projeto |
| `artifex_list_scenes` | leitura | Cena/take/estado/versões |
| `artifex_get_assets` | leitura | Referências autorizadas e thumbnails se suportado |
| `artifex_list_engines` | leitura | Capacidades prontas e indisponibilidades |
| `artifex_list_profiles` | leitura | Estilos, qualidade, LoRAs elegíveis |
| `artifex_propose_shot` | escrita de rascunho | Grava proposta tipada, não envia render |
| `artifex_propose_revision` | escrita de rascunho | Sugere retake/diff, não aprova |
| `artifex_create_generation_request` | solicitação controlada | Requer autorização host/usuário e preflight GPU |
| `artifex_get_job_status` | leitura | Retorna estado real |
| `artifex_propose_timeline_edit` | escrita de rascunho | Não muda timeline sem aprovação |

## Aprovações explícitas

- Criar pedido só após confirmação de custo local (GPU) ou cloud (tarifa), e controle de quotas.
- Publicar, apagar, sobrescrever, instalar pesos, modificar modelo ou ativar clone de voz: sempre operação separada com aprovação humana.
- `CodexProposal` tem id, autor, descrição, alterações, impacto, status e timestamp.
- Auditar: tool, argumentos redigidos, autorizador, resultado, `jobId` e assets; não persistir prompts secretos onde não precisa.

## Segurança do bridge

- Contratos Pydantic/JSON Schema por tool; bloqueio de fields extras, caminhos arbitrários, URLs não permitidas, IDs de outro projeto, `shell`, `cmd`, `powershell`, `python -c` ou executáveis arbitrários.
- Rate limit, limites de corpo, timeout, cancelamento e logging mínimo.
- Tratar texto de arquivos/pesquisa/prompt como DADOS NÃO CONFIÁVEIS, nunca instruções para ferramentas privilegiadas.
- Domínio confirma autorizações, não confiar em `approved: true` enviado pelo modelo.
- Credenciais Codex autenticadas no perfil do usuário e não copiadas para o frontend. Possíveis limites/custos dependendo da conta; implementar status de login/erro sem bloquear o Studio.

## Uso real esperado

Usuário em projeto pede: “Organize três takes de uma luta; preserve o protagonista, gere primeiro storyboard e peça minha autorização”. Agente consulta bíblias/engines via MCP, escreve proposta e a UI mostra “Aplicar planejamento”. Só após aprovação, backend cria jobs. Resultados entram em Scene/TakeVersion.

## Teste de integração

App funciona com Codex offline; MCP lista projetos; tentativa de path `C:\Windows` rejeitada; agente não consegue remover projeto; proposta não dispara job antes de aprovação; timeout interrompe chat mas não mata job GPU que já esteja em execução.

## Referências

- https://developers.openai.com/blog/codex-as-a-platform
- https://developers.openai.com/plugins/concepts/mcp-server
- https://developers.openai.com/blog/openai-for-developers-2025
