import landscape from '../assets/demo/atlas-boreal.webp'

export function CameraDirection({ reference, value, onChange, guidedZoom, savedDirection }: {
  reference?: string; value: string; onChange: (value: string) => void; guidedZoom: boolean; savedDirection?: string
}) {
  const choices = [
    { name: 'Livre', prompt: '', motion: '' },
    ...(savedDirection ? [{ name: 'Plano salvo na cena', prompt: savedDirection, motion: '' }] : []),
    { name: 'Câmera fixa', prompt: 'Câmera fixa em tripé, com o mesmo enquadramento durante o take.', motion: 'locked' },
    { name: 'Aproximação lenta', prompt: 'A câmera se aproxima lentamente do sujeito em uma trajetória contínua.', motion: 'push' },
    { name: 'Deslocamento lateral', prompt: 'A câmera se desloca lentamente para a direita, paralela ao sujeito.', motion: 'lateral' },
    { name: 'Recuo com revelação', prompt: 'Recue a câmera gradualmente para revelar o ambiente ao redor do sujeito.', motion: '' },
    { name: 'Órbita à esquerda', prompt: 'Contorne o sujeito pela esquerda mantendo-o no centro do quadro.', motion: '' },
    { name: 'Órbita à direita', prompt: 'Contorne o sujeito pela direita mantendo-o no centro do quadro.', motion: '' },
    { name: 'Subida de grua', prompt: 'Eleve a câmera e incline-a para baixo para acompanhar o sujeito.', motion: '' },
    { name: 'Travelling à esquerda', prompt: 'Desloque a câmera à esquerda paralelamente ao sujeito, com paralaxe no primeiro plano.', motion: '' },
    { name: 'Câmera na mão', prompt: 'Filme com câmera na mão, com oscilações discretas de um operador.', motion: '' },
    { name: 'Mudança de foco', prompt: 'Transfira o foco do primeiro plano para o sujeito ao fundo.', motion: '' },
  ]
  const current = choices.find(choice => choice.prompt === value) ?? choices[0]
  return <div>
    <label className="field">Direção textual de câmera<select aria-label="Direção textual de câmera" value={value} onChange={e => onChange(e.target.value)}>
      {choices.map(choice => <option key={choice.name} value={choice.prompt}>{choice.name}</option>)}
    </select></label>
    <p className="panel-note">{value && value === savedDirection ? 'O plano acompanha o pedido como texto. O enquadramento final depende do motor.' : guidedZoom ? 'Este modo também oferece zoom central testado em Enquadramento final.' : 'Neste modo, os movimentos do catálogo são instruções de texto para o motor.'}</p>
    {value && !current.motion && <p className="panel-note">{value}</p>}
    {value && current.motion && <figure className="camera-example"><div><img className={'camera-' + current.motion}
      src={reference ? '/v1/assets/' + reference + '/thumbnail' : landscape} alt="" /></div>
      <figcaption>Exemplo de movimento · {current.name}. A instrução acompanha o pedido ao motor.</figcaption></figure>}
  </div>
}

