# Handover: the umpire's board (table tennis)

Working note, in a commit of its own: **drop this commit before opening the pull request.**

## State

- Branch `feat/table-tennis-score-board`: ONE commit on top of `fix/table-tennis-strokes` (e1632f2, draft [fork #9](https://github.com/yluom/nitomatch/pull/9)), then this note. The strokes stand on [#94](https://github.com/nitocode/nitomatch/pull/94), [#95](https://github.com/nitocode/nitomatch/pull/95), [#96](https://github.com/nitocode/nitomatch/pull/96). [#98](https://github.com/nitocode/nitomatch/pull/98) (the strokes, upstream) was closed on 27 December: rebase if that branch moves.
- The table tennis tests, `ruff check` and `ruff format --check` pass. NOT run: the other sports' tests, the frontend build (one line changed in `play.ts`), the app itself with a board.
- The weights are published: [table-tennis-board-v1](https://github.com/yluom/nitomatch/releases/tag/table-tennis-board-v1). `python scripts/download_models.py` fetches and checks them. Taught again by `python -m nitomatch.sports.table_tennis.board_train` (6 minutes on the processor, fetches the twelve fonts).
- No pull request is open for this work.

## How it works

`board.py`: `find` (two numbers side by side that evolve as a score) → `read` (twice a second) → `looks`, kept in the rallies' cache under `board` → `shown` (what it says between two rallies) → `scoring.decode(board=...)`. The costs of a hidden, late or wrong board are the `SHOWN_*` constants of `scoring.py`; `UNFINISHED` and `IN_GAME` make a video stop with its match.

## Figures

Right winners, on the points whose rally is found (14 of 211 are not). **Measured on all the pending pull requests together, not on this branch.**

| | Before | Without the board | With the board |
|---|---|---|---|
| Match 1 | 49/58 | 52/58 | 57/58 |
| Match 2, kept aside, set nothing | 52/62 | 51/62 | 59/62 |
| Match 3 | 57/77 | 57/77 | 74/77 |
| All | 158/197 (80 %) | 160/197 (81 %) | 190/197 (96 %) |
| Games with the right score | 8/11 | 11/11 | 11/11 |

Rallies that are not points but are counted: 4 with the board; on match 2, 3 instead of 1.

## Left to do

1. Measure on this branch, before (`fix/table-tennis-strokes`) and after: the strokes change the rallies. Then correct the figures in `docs/table-tennis.md`, `CHANGELOG.md` and the commit's message.
2. The video and the picture (before / after) call the match kept aside "match 3"; the pull request of the strokes calls it "match 2". Make them again with "match 2".
3. Run the frontend build and the whole test suite; try a match with a board in the app.
4. Open a DRAFT on the fork only, based on `fix/table-tennis-strokes`. Upstream only once its owner has looked at it and said yes.
5. When [#91](https://github.com/nitocode/nitomatch/pull/91) is merged: in `board.py` replace the two `cv2.VideoCapture(str(video))` by `Capture(video)` from `nitobad.video`, and give `Capture` a `retrieve()` (as its `read()`, on `self._cap.retrieve()`). Without it, a video whose pixels are not square is read squeezed.

## For the pull request

- Lead with the rates before and after, with the counts, and the match that set nothing. Short TL;DR, the video and the picture under "## Before / after", one plain sentence each. Nobody recognisable, no name of a private video.
- Say plainly: **the truth was read by eye on that same board**, so the 96 % partly checks the board against itself; the 81 % without it does not.
- Say plainly: three matches of one evening, one hall, one model of board, numbers nine pixels tall. Other boards were only tried on drawings (six fonts never seen: 93 to 98 % of the numbers read, wrong while sure on less than 1 %).
- Reading the board adds minutes: 2 min 45 for a match of 18 minutes, on the processor.

## Known faults

- The umpire turns a wrong page and mends it a few points later: followed when the rallies are unsure. The two points wrong in match 3 are there.
- When a rally that is no point comes right beside a real one, the wrong one of the two may be counted.
- Without a board, the points marked "to check" are poorly chosen: 54 marked, 15 of the 33 wrong ones among them. And correcting them made the last game of match 2 end at 11-5 instead of 11-9: not looked into.

## Tried without success, for videos without a board

- Six endings of the last ball with the air's drag, tighter tolerances, more features: nothing.
- What the players do after the point (their way aside, 1 to 2.5 s after): tells something (AUC 0.74 and 0.66), but 109 → 110 or 111 right of 135 in the score's search. Not kept.
- The sound after the last stroke: no better than sound taken at a wrong moment. But the sound comes 107 ms after the picture in these videos, and once shifted it hears the bounces (AUC 0.93 and 0.94, taught on one match, tried on the other) and the strokes (0.83 and 0.85). Not used anywhere yet: worth trying to find the strokes and bounces the picture misses.

## Only on the first computer, to be copied by hand

The videos and their analyses, the truth of the points, the measuring scripts, the video and the picture of the pull request. Private: never commit them. Without them the figures cannot be measured again.
