# Instruções permanentes de engenharia do ARTIFEX

## Distribuição web — ordem do proprietário, 2026-11-25

O ARTIFEX é acessado pelo navegador em `https://artifex.pemaratech.com.br`. API, worker e RTX 5090 permanecem no computador de produção. O gateway usa o login, as contas e a validação de sessão do Maestro. O escopo público termina no gateway autenticado. [Operação web](docs/17_WEB_DOMINIO.md)

## Pedidos ao Codex e continuação de filmes — ordem do proprietário, 2026-11-24

Todo pedido em linguagem natural de criação, continuação e edição no ARTIFEX chega ao Codex via App Server. O Codex coordena as ferramentas do ARTIFEX via MCP e encaminha a geração qualificada ao ComfyUI pelo domínio e worker. A aba **Continuação e edição** leva ao Codex o contexto do projeto, da montagem e das mídias selecionadas. O Codex executa o pedido no projeto em revisões recuperáveis e usa o ComfyUI quando a continuação precisa de material novo. O app controla as autorizações para operações com impacto e lê o estado dos jobs e da timeline no backend. Esta ordem atualiza os trechos anteriores que tratavam o Codex como opcional nos pedidos. A integração e os limites estão em `docs/09_CODEX_MCP.md`.

1. **Identidade e escopo:** ARTIFEX = produto NOVO. Não criar “Maestro 5.0”. Só reusar componentes legados via adapters auditados, em runtime isolado.
2. **Usuário primeiro:** modo Simples sempre padrão, controle Avançado recolhido; o botão deve fazer algo real ou estar claramente desativado.
3. **Fonte da verdade:** `docs/`, `contracts/`, `references/open_source_lock.json`; contratos e evidências antes de integrar código de terceiros.
4. **Pilares:** Cinema, Imago, Sonus, Musica, Forma, Projetos, Codex; backend separa Media, Project, Generation, ModelCapability, Asset, Timeline, Voice, Agent.
5. **Autoridade:** usuário aprova despesas, downloads, publicação, exclusão, clonagem de voz, alterações destrutivas e render de alta VRAM; Codex só propõe/solicita por API autorizada.
6. **Arquitetura:** UI React/TS no navegador; gateway web autenticado; API FastAPI em loopback; worker independente; modelo/ComfyUI separado; operações privilegiadas decididas pela API.
7. **Não mentir:** status da geração vem de jobs; readiness vem do runtime; não usar tempos/resoluções de exemplo como capacidade real.
8. **Recursos:** filas duráveis, idempotência, locks, cancelamento e recuperação; sem force kill de trabalhos sem ownership comprovada.
9. **Referências:** código MIT/Apache pode ser adaptado com atribuição; GPL só via integração por processo/serviço revisada ou estudo. Preserve copyright, notice e licença. Nunca integrar binários de origem desconhecida.
10. **Segurança:** loopback, token/capabilities, restrição de paths, limites de upload, validação MIME por assinatura, SSRF/CSRF/XSS e logs redigidos; defesa em profundidade. Principais mudanças requerem testes.
11. **UX:** `#12355B`, `#FF6A00`, `#FFFFFF` e secundárias definidas; sem gradientes excessivos e sem muito brilho.
12. **Preservar dados:** sem edição direta em bancos legados; importação copy-only com checksums; nunca confiar em paths enviados pelo browser.
13. **Boas práticas:** mudanças pequenas, modularidade, testes claros, registro em `evidence/`, sem commits gigantes; especifique a fase no commit.
14. **Ao concluir cada fase:** resumo do que mudou, evidência de comandos executados, pendências e riscos; não mascarar falhas.
15. **Não planejar no lugar de executar:** depois de ler a fase, implemente o escopo solicitado, não permaneça só descrevendo intenção.

## Definition of done por arquivo

- Typecheck/lint/format adequados; testes de API e UX; mensagens de erro úteis; contratos atualizados; sem segredo; nenhum caminho hardcoded com dados pessoais; suporte Windows; reversão sem perda.

## Responsabilidade de engenharia

Codex implementa, consolida e testa na sessão principal. O usuário dirige o produto e aprova as produções. O protocolo é Codex App Server + MCP ARTIFEX. O planejamento vigente está em `docs/13_ROADMAP_E_TAREFAS.md`.

## Continuidade fotográfica em produções com múltiplos takes

No Maestro e no ARTIFEX, use a skill pemara-continuidade-de-luz e a função de revisão do agente de continuidade. Registre o quadro-mestre escolhido para o cenário antes de gerar as âncoras e confira ambas contra a mesma referência. Calibre cada novo ângulo nos mesmos materiais, documente as fontes e seus efeitos previstos, preserve a versão de luz no pedido e confira o vídeo completo. O recibo de geração deve identificar as referências realmente ligadas ao modelo. Preserve a aprovação humana.
