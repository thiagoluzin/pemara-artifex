import type { CameraPlan } from './types'

type Point = readonly [number, number, number]

export function cameraAt({ opening, closing }: CameraPlan, position: number) {
  const range = (a: number, b: number) => a + (b - a) * position
  const arc = ((closing.azimuthDeg - opening.azimuthDeg + 540) % 360) - 180
  return {
    azimuthDeg: ((opening.azimuthDeg + arc * position + 540) % 360) - 180,
    elevationDeg: range(opening.elevationDeg, closing.elevationDeg),
    distanceM: range(opening.distanceM, closing.distanceM),
    lensMm: range(opening.lensMm, closing.lensMm),
    targetHeightM: range(opening.targetHeightM, closing.targetHeightM),
  }
}

export function drawCamera(canvas: HTMLCanvasElement, plan: CameraPlan, position: number) {
  const context = canvas.getContext('2d')
  if (!context) return
  const { width, height } = canvas
  const pose = cameraAt(plan, position)
  const azimuth = pose.azimuthDeg * Math.PI / 180
  const elevation = pose.elevationDeg * Math.PI / 180
  const sinAz = Math.sin(azimuth), cosAz = Math.cos(azimuth)
  const sinEl = Math.sin(elevation), cosEl = Math.cos(elevation)
  const focalPx = pose.lensMm / 36 * width
  const near = 0.2

  function cameraPoint([x, y, z]: Point): Point {
    const relativeY = y - pose.targetHeightM
    const radial = sinAz * x + cosAz * z
    return [
      cosAz * x - sinAz * z,
      cosEl * relativeY - sinEl * radial,
      pose.distanceM - cosEl * radial - sinEl * relativeY,
    ]
  }

  function screenPoint([x, y, depth]: Point): [number, number] {
    return [width / 2 + focalPx * x / depth, height / 2 - focalPx * y / depth]
  }

  function clip(a: Point, b: Point): Point {
    const t = (near - a[2]) / (b[2] - a[2])
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, near]
  }

  const line = (start: Point, end: Point) => {
    const a = cameraPoint(start), b = cameraPoint(end)
    if (a[2] < near && b[2] < near) return
    context.moveTo(...screenPoint(a[2] < near ? clip(a, b) : a))
    context.lineTo(...screenPoint(b[2] < near ? clip(b, a) : b))
  }

  context.fillStyle = '#101b2c'
  context.fillRect(0, 0, width, height)
  context.lineWidth = 1
  context.strokeStyle = '#36506b'
  context.beginPath()
  for (let i = -12; i <= 12; i++) {
    line([i, 0, -12], [i, 0, 12])
    line([-12, 0, i], [12, 0, i])
  }
  context.stroke()

  context.strokeStyle = '#7895b4'
  context.lineWidth = 2
  context.beginPath()
  line([-12, 0, 0], [12, 0, 0])
  line([0, 0, -12], [0, 0, 12])
  context.stroke()

  context.strokeStyle = '#ff8a3d'
  context.beginPath()
  for (const x of [-0.3, 0.3]) {
    for (const z of [-0.3, 0.3]) line([x, 0, z], [x, 1.75, z])
  }
  for (const y of [0, 1.75]) {
    line([-0.3, y, -0.3], [0.3, y, -0.3])
    line([0.3, y, -0.3], [0.3, y, 0.3])
    line([0.3, y, 0.3], [-0.3, y, 0.3])
    line([-0.3, y, 0.3], [-0.3, y, -0.3])
  }
  context.stroke()

  context.strokeStyle = '#f1f5ff'
  context.lineWidth = 1
  context.beginPath()
  context.moveTo(width / 2 - 7, height / 2)
  context.lineTo(width / 2 + 7, height / 2)
  context.moveTo(width / 2, height / 2 - 7)
  context.lineTo(width / 2, height / 2 + 7)
  context.stroke()
}
