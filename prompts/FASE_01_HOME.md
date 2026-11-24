# PROMPT — FASE 01: Experiência de criação

Implemente apenas UI/UX com base em `docs/03_UX_E_DESIGN_SYSTEM.md`, contratos e preview aprovada. Home é simples: três cartões Cinema/Imago/Sonus; projetos recentes; painel Nova criação por contexto, logo ARTIFEX, barra de busca e sidebar curta. Avançado fica recolhido.

- Cinema: entrada por texto/imagem/vídeo quando compatível, duração, aspecto, qualidade, estilo, motor Auto/explicito, upload de referências; aviso de takes múltiplos para durações longas.
- Imago: gerar imagem, editar máscara, proporção, tamanho, qualidade, estilo, motor, múltiplas variantes (sem fake render).
- Sonus: Música, Narração, SFX, Clonar/Converter voz. Campos específicos por tarefa, bloco de consentimento quando voz.
- Renderizar estados `not installed`, `unavailable`, `ready` vindos da API. Não inventar motor conectado.
- Ações reais: trocar formulários, validar dados, salvar rascunhos, criar pedido via API quando disponível; else exibir estado claro.
- Vitrine de imagens com miniaturas somente de assets do projeto ou fixtures DEMO com identificação, nunca usar mídia externa não licenciada.

Testes: TypeScript build, foco teclado, tela 1440x900/390x844, form validation, nenhuma regressão em api health. Salvar evidence/fase_01.md.
