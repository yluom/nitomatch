// Which points of a match to watch: what is asked of them, seen from one player, and the choices of the page. Two
// choices that answer the same question replace each other; the others add up.
import type { How, MatchPoint } from './api'
import { doubtful } from './play'

/** what a point must be; an empty answer asks nothing */
export interface Wanted {
  serve: '' | 'mine' | 'theirs'
  /** who won it, or how it was lost or won */
  end: '' | 'won' | 'lost' | 'myFault' | 'myWinner'
  /** strokes at least */
  strokes: number
  /** only those whose reading is not sure */
  check: boolean
}
export const ANY: Wanted = { serve: '', end: '', strokes: 1, check: false }

/** a rally is long from here on, as the analysis reads strokes: below, its count moves more from a reading to another */
const LONG = 7
export const CHOICES = {
  long: { strokes: LONG },
  myServe: { serve: 'mine' },
  theirServe: { serve: 'theirs' },
  won: { end: 'won' },
  lost: { end: 'lost' },
  myFault: { end: 'myFault' },
  check: { check: true },
} as const satisfies Record<string, Partial<Wanted>>
export type Choice = keyof typeof CHOICES

/** the winners are some of the points won, and any number of strokes above one is a long rally asked */
export function isOn(wanted: Wanted, c: Choice): boolean {
  if (c === 'long') return wanted.strokes > 1
  if (c === 'won') return wanted.end === 'won' || wanted.end === 'myWinner'
  return Object.entries(CHOICES[c]).every(([k, v]) => wanted[k as keyof Wanted] === v)
}
/** what is asked once the choice is touched: added, or taken back */
export function touched(wanted: Wanted, c: Choice): Wanted {
  const keys = Object.keys(CHOICES[c]) as (keyof Wanted)[]
  const back = Object.fromEntries(keys.map((k) => [k, ANY[k]]))
  return { ...wanted, ...(isOn(wanted, c) ? back : CHOICES[c]) }
}

const FAULTS: (How | null)[] = ['net', 'out', 'serve_fault']

export function fits(p: MatchPoint, wanted: Wanted, me: number): boolean {
  const won = p.winner === me
  const { serve, end } = wanted
  return (
    (!serve || (p.server === me) === (serve === 'mine')) &&
    (!end || won === (end === 'won' || end === 'myWinner')) &&
    (end !== 'myFault' || FAULTS.includes(p.how)) &&
    (end !== 'myWinner' || p.how === 'winner') &&
    p.strokes >= wanted.strokes &&
    (!wanted.check || doubtful(p) || p.missed_before > 0)
  )
}
export const asksNothing = (w: Wanted) => (Object.keys(ANY) as (keyof Wanted)[]).every((k) => w[k] === ANY[k])
