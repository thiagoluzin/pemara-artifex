import { useRef } from 'react'
import { extractVideoFrame, useWorkspaceAction } from './api'
import { Feedback } from './Shared'

export function ContinueVideo({ videoId, projectId }: { videoId: string; projectId: string }) {
  const action = useWorkspaceAction()
  const button = useRef<HTMLButtonElement>(null)

  async function prepare() {
    const source = window.location.hash
    const anchor = await action.run(videoId, requestId => extractVideoFrame(videoId, 'last', requestId, projectId))
    // A slow extraction must not pull the editor away from another file.
    if (!anchor || !button.current || window.location.hash !== source) return
    const orientation = anchor.height && anchor.width && anchor.height > anchor.width ? 'vertical' : 'horizontal'
    window.location.hash = `#cinema/${projectId}/${anchor.id}/continuar/${orientation}`
  }

  return <div className="continue-video">
    <button ref={button} type="button" className="workspace-button hf-action-accent" disabled={action.busy}
      onClick={() => void prepare()}>
      {action.busy ? 'Preparando o último quadro…' : 'Continuar do último quadro'}
    </button>
    <Feedback error={action.error?.message} />
  </div>
}
