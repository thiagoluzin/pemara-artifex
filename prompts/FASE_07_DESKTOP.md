# PROMPT — FASE 07: Desktop Windows, confiabilidade e distribuição

Encapsular UI pronta em Tauri 2/Rust Windows. Sidecar Python isolado conforme docs oficiais Tauri, com verificações de bind localhost, token, restart limitado e shutdown limpo apenas para processos filhos identificados. Não incorporar ComfyUI/pesos no installer por default. Separar app/config/dados; permitir selecionar raiz de dados. Implementar auto diagnóstico, backup/restore de projeto, logs locais redigidos, export/zip projeto.

Testar instalação em perfil Windows novo; ffmpeg, Python sidecar, Tauri/WebView2, execução sem privilégios admin, Windows Defender, cancelamento, atualização/rollback, desinstalar sem apagar mídias por default. Sem publicar binário ou release automaticamente.
