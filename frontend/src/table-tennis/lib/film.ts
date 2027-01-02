// Where to put the camera, and what a camera sees of the table: the drawings of "How to film" (FilmGuide.vue,
// FilmView.vue). Metres, as in table.ts.
import type { V3 } from './play'
import { HEIGHT, LENGTH, NET_Y, WIDTH } from './table'

const FLOOR = -HEIGHT
/** how far the phone stands from the corner of the table, at 45 degrees, and how high over the floor */
export const AWAY = 4
export const HIGH = 1.8

// On the side of the forehand corner of a right-hander at end 0. They stand at their backhand corner: they hide neither
// the table nor the score board beside the net, as they would from nearer to the table's axis.
export const CAMERA = { x: WIDTH + AWAY * Math.SQRT1_2, y: -AWAY * Math.SQRT1_2 }

/** where the players stand, end 0's first, and the score board: beside the net, parallel to the table */
export const STANDS: [number, number][] = [
  [0.3, -0.95],
  [WIDTH - 0.35, LENGTH + 0.8],
]
export const BOARD = { x: -1.1, y: NET_Y, long: 0.7, low: 0.05, high: 0.4 }

export interface Camera {
  eye: V3
  to: V3
  /** the angle of view across the picture, degrees */
  wide: number
}
/** a camera `far` metres from the middle of the table, `angle` degrees off its axis, `high` over the floor */
export const around = (angle: number, far: number, high: number): V3 => {
  const a = (angle * Math.PI) / 180
  return [WIDTH / 2 + far * Math.sin(a), NET_Y - far * Math.cos(a), high + FLOOR]
}

export interface Seen {
  x: number
  y: number
  /** pixels per metre there */
  k: number
}
/** where a camera puts a place of the hall in a picture `w` by `h` */
export function eyeOf({ eye, to, wide }: Camera, w: number, h: number): (p: V3) => Seen {
  const [fx, fy, fz] = to.map((v, i) => v - eye[i])
  const flat = Math.hypot(fx, fy)
  const all = Math.hypot(flat, fz)
  const f = w / 2 / Math.tan((wide * Math.PI) / 360)
  return (p) => {
    const [x, y, z] = p.map((v, i) => v - eye[i])
    const along = (x * fx + y * fy) / flat
    const k = f / ((along * flat + z * fz) / all)
    return { x: w / 2 + (k * (x * fy - y * fx)) / flat, y: h / 2 - (k * (z * flat - along * fz)) / all, k }
  }
}
