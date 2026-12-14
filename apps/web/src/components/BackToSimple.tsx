export function BackToSimple({ onClick, disabled = false }: { onClick: () => void; disabled?: boolean }) {
  return <button type="button" className="workspace-button back-to-simple" disabled={disabled} onClick={onClick}>
    <span aria-hidden="true">←</span> Modo simples
  </button>
}
