import { useLayoutEffect, useRef, useState } from 'react'
import type { Ref } from 'react'
import type { ModuleId } from '../types'
import { useCapabilities } from '../useCapabilities'
import { useCodexConversation } from '../useCodexConversation'
import type { ConversationTurn, Preferences } from '../useCodexConversation'
import { AdvancedPreferences } from './AdvancedPreferences'

interface CreatePanelProps {
  module: ModuleId
  onModuleChange: (id: ModuleId) => void
  headingRef: Ref<HTMLHeadingElement>
}

const MODES = [
  { id: 'cinema', label: 'Vídeo', example: 'Crie uma cena curta de um farol acendendo ao anoitecer.' },
  { id: 'imago', label: 'Imagem', example: 'Quero uma imagem do mesmo farol visto do mar.' },
  { id: 'sonus', label: 'Áudio', example: 'Crie uma trilha instrumental calma, com piano e som do mar.' },
] as const

const MESSAGES: Record<string, string> = {
  CODEX_BRIDGE_NOT_CONFIGURED: 'A conversa com o Codex está desativada nesta sessão do ARTIFEX.',
  CODEX_EXECUTABLE_MISSING: 'O executável do Codex não foi encontrado neste computador.',
  CODEX_LOGIN_REQUIRED: 'Entre no Codex com a sua conta ChatGPT e verifique a conexão novamente.',
  CODEX_ACCOUNT_UNSUPPORTED: 'A conversa requer uma sessão ChatGPT no Codex.',
  CODEX_CONFIG_UNSUPPORTED: 'O ARTIFEX não conseguiu iniciar o Codex com as permissões da conversa.',
  CODEX_CONNECTION_LOST: 'A conexão local com o Codex foi interrompida.',
  CODEX_FORBIDDEN: 'A conversa exige uma sessão local autorizada do ARTIFEX.',
  CODEX_INVALID_REQUEST: 'Confira o pedido e as preferências selecionadas.',
  CODEX_TIMEOUT: 'O Codex excedeu o tempo de resposta da ponte.',
  CODEX_USAGE_LIMIT: 'O Codex atingiu um limite de uso da conta.',
  CODEX_TURN_FAILED: 'O Codex não concluiu o pedido.',
  CODEX_EMPTY_REPLY: 'O Codex concluiu o pedido sem uma resposta em texto.',
  CODEX_BUSY: 'Há um pedido em andamento em outra sessão do ARTIFEX.',
  CODEX_RATE_LIMIT: 'Aguarde um minuto para enviar outro pedido.',
  CODEX_REQUEST_UNKNOWN: 'O ARTIFEX não conseguiu localizar esse pedido. O rascunho foi preservado.',
  CODEX_REQUEST_TOO_LARGE: 'O pedido excede o tamanho permitido.',
  CODEX_REQUEST_CONFLICT: 'O pedido entrou em conflito com o estado da conversa.',
  CODEX_STATUS_UNCONFIRMED: 'A conexão caiu durante o pedido. Consulte o estado para retomar a conversa.',
}

const TURN_MESSAGES = {
  pending: 'Enviando ao Codex…', running: 'Codex está respondendo…',
  cancelling: 'Aguardando o cancelamento…', completed: 'Resposta concluída.',
  canceled: 'Pedido cancelado. O rascunho foi preservado.', failed: 'O pedido falhou.',
  unconfirmed: 'Aguardando confirmação do pedido.',
}

function Transcript({ entries, module }: { entries: ConversationTurn[]; module: ModuleId }) {
  const log = useRef<HTMLOListElement>(null)
  const pinned = useRef(true)

  useLayoutEffect(() => {
    if (pinned.current && log.current) log.current.scrollTop = log.current.scrollHeight
  }, [entries])

  if (entries.length === 0) return null
  return (
    <ol className="transcript" aria-label={`Conversa de ${module}`} ref={log} tabIndex={0}
      onScroll={(event) => {
        const { scrollHeight, scrollTop, clientHeight } = event.currentTarget
        pinned.current = scrollHeight - scrollTop - clientHeight < 32
      }}>
      {entries.map((entry) => (
        <li key={entry.requestId}>
          {entry.contextReset && <p className="panel-note">Nova sessão do Codex. As mensagens anteriores ficaram no painel.</p>}
          <p className="conversation-message"><strong>Você</strong>{entry.prompt}</p>
          {entry.text && <p className="conversation-message"><strong>Codex</strong>{entry.text}</p>}
        </li>
      ))}
    </ol>
  )
}

export function CreatePanel({ module, onModuleChange, headingRef }: CreatePanelProps) {
  const [drafts, setDrafts] = useState<Record<ModuleId, string>>({ cinema: '', imago: '', sonus: '' })
  const [preferences, setPreferences] = useState<Record<ModuleId, Preferences>>({ cinema: {}, imago: {}, sonus: {} })
  const { state, retry, markUnavailable } = useCapabilities()
  const chat = useCodexConversation((turn) => {
    setDrafts((current) => current[turn.module].trim() === turn.prompt
      ? { ...current, [turn.module]: '' } : current)
  }, markUnavailable)
  const mode = MODES.find(({ id }) => id === module)
  const draft = drafts[module]
  const latest = chat.turns[module].at(-1)
  const busyHere = chat.active === module
  const canSend = state.status === 'available' && !chat.active && !!draft.trim() && latest?.status !== 'unconfirmed'
  const statusMessage = state.status === 'checking' ? 'Consultando a API local…'
    : state.status === 'error' ? 'Não foi possível consultar a API local do ARTIFEX.'
      : state.status === 'available' ? 'Codex conectado.'
        : MESSAGES[state.reason] ?? 'A conversa com o Codex está indisponível.'
  const turnMessage = latest && (
    busyHere && latest.status === 'unconfirmed' ? 'Consultando o pedido…'
      : latest.error ? MESSAGES[latest.error] ?? TURN_MESSAGES.failed : TURN_MESSAGES[latest.status]
  )

  return (
    <aside className="panel" id="create-panel" aria-labelledby="panel-title">
      <h2 id="panel-title" ref={headingRef} tabIndex={-1}>Nova criação</h2>

      <div className="panel-tabs" role="group" aria-label="Tipo de criação">
        {MODES.map(({ id, label }) => (
          <button
            key={id}
            type="button"
            aria-pressed={module === id}
            className={`panel-tab${module === id ? ' active' : ''}`}
            onClick={() => onModuleChange(id)}
          >
            {label}
          </button>
        ))}
      </div>

      <Transcript key={module} entries={chat.turns[module]} module={module} />
      <form className="creation-form" onSubmit={(event) => {
        event.preventDefault()
        if (canSend) chat.send(module, draft.trim(), { ...preferences[module], style: preferences[module].style?.trim() || undefined })
      }}>
        <div className="field">
          <label htmlFor="creation-request">O que você quer pedir ao Codex?</label>
          <textarea
            id="creation-request"
            value={draft}
            onChange={(event) => setDrafts((current) => ({ ...current, [module]: event.target.value }))}
            placeholder={mode?.example}
            maxLength={24000}
            rows={4}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && !event.nativeEvent.isComposing) {
                event.preventDefault()
                event.currentTarget.form?.requestSubmit()
              }
            }}
          />
        </div>

        <button type="submit" className="btn-primary" disabled={!canSend}
          aria-describedby={state.status === 'available' ? 'codex-usage' : 'assistant-status'}
          aria-keyshortcuts="Control+Enter Meta+Enter">Enviar ao Codex</button>
        {state.status === 'available' && <p className="panel-note" id="codex-usage">O envio usa a conta ChatGPT deste computador e pode consumir sua cota.</p>}

        <div className="creation-status">
          <p className="panel-note" id="assistant-status" role="status">{statusMessage}</p>
          {(state.status === 'available' || state.status === 'unavailable') && (
            <p className="panel-note" id="engine-status">{state.generationReady ? 'Motores de geração disponíveis.' : 'Motores de geração indisponíveis.'}</p>
          )}
          {(state.status === 'error' || (state.status === 'unavailable' && state.reason !== 'CODEX_BRIDGE_NOT_CONFIGURED')) && (
            <button type="button" className="text-button" onClick={retry}>Verificar conexão</button>
          )}
          {(turnMessage || chat.active) && (
            <p className="panel-note" role="status" aria-label="Estado do pedido">
              {chat.active && !busyHere ? 'Há um pedido em andamento em outro módulo.' : turnMessage}
            </p>
          )}
          {busyHere && latest && ['pending', 'running', 'cancelling'].includes(latest.status) && (
            <button type="button" className="text-button" disabled={chat.canceling || latest.status === 'cancelling'}
              onClick={() => void chat.cancel(latest)}>{chat.canceling ? 'Solicitando cancelamento…' : 'Cancelar pedido'}</button>
          )}
          {busyHere && chat.cancelError && <p className="panel-note" role="alert">O cancelamento não foi confirmado. Tente novamente.</p>}
          {latest?.status === 'unconfirmed' && (
            <button type="button" className="text-button" disabled={!!chat.active} onClick={() => chat.recover(latest)}>Consultar pedido</button>
          )}
        </div>

        <AdvancedPreferences module={module} value={preferences[module]}
          onChange={(value) => setPreferences((current) => ({ ...current, [module]: value }))} />
      </form>
    </aside>
  )
}
