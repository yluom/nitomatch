// What a correction changed beyond what was asked. The score is worked out again as a whole: for a game to end as it
// should, the engine may give another point to the other player, leave a rally out or count one more.
import type { Match, MatchPoint, Side } from './api'

export interface Change {
  kind: 'winner' | 'gone' | 'new' | 'missed'
  /** the point as it is now, or as it was when it is gone */
  point: MatchPoint
  /** what to ask for to have it as it was; null when nothing can be asked */
  back: { winner: Side } | { ignore: true } | null
}

type Overrides = Match['settings']['point_overrides']
const SIDES: Side[] = ['A', 'B']
const wordOn = (o: Overrides, t0: number) => {
  const k = Object.keys(o || {}).find((k) => Math.abs(Number(k) - t0) <= 0.6)
  return k === undefined ? '' : JSON.stringify(o[k])
}

export function changes(before: Match, after: Match): Change[] {
  const was = new Map(before.points.map((p) => [p.t0, p]))
  const is = new Set(after.points.map((p) => p.t0))
  const asked = (p: MatchPoint) =>
    wordOn(before.settings.point_overrides, p.t0) !== wordOn(after.settings.point_overrides, p.t0)
  const out: Change[] = []
  for (const p of after.points) {
    const old = was.get(p.t0)
    if (!asked(p)) {
      if (!old) out.push({ kind: 'new', point: p, back: { ignore: true } })
      else if (old.winner !== p.winner) out.push({ kind: 'winner', point: p, back: { winner: SIDES[old.winner] } })
    }
    if (old && old.missed_before !== p.missed_before) out.push({ kind: 'missed', point: p, back: null })
  }
  for (const p of before.points)
    if (!is.has(p.t0) && !asked(p)) out.push({ kind: 'gone', point: p, back: { winner: SIDES[p.winner] } })
  return out.sort((a, b) => a.point.t0 - b.point.t0)
}
