# Undervisited Radar v4

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/bookingcoconut168/undervisited-radar-v4/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/bookingcoconut168/undervisited-radar-v4/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A simple, deterministic forecaster (Python standard library only) that
ranks the Roblox games under 25,000 visits most likely to pass 100,000
visits within 30 days.

Bounty: https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4

## Method

- **Week-kind gate.** The median day-14/day-1 drift of established games
  (>= 25k visits) tells what kind of week it is: under 0.83 means a
  no-breakout week, so the answer is an empty list; 1.25 and up is viral
  (10 picks); 1.0 and up is normal (6 picks); otherwise quiet (3 picks).
- **Spike cut.** A day is replaced by the baseline only when it is
  both far above it (2.7x the median of the lower half of the nonzero
  values) and a sharp jump from the day before (3x): a one-day
  explosion, whether mid-series or at the very end. The baseline uses
  the lower half because a spike that occupies half the window inflates
  the plain median until its own decaying tail sits under the cap. And
  a spike is an event, not a day: once one is cut, every following day
  above the cap is cut too, until one falls back to the cap. Gradual
  growth is never cut.
- **Projection.** For each eligible game with at least 4 days of visits:
  the mean of the last 3 days, grown at its whole-series log-growth rate
  (clipped to 0..0.10/day) for 30 days, plus current visits, times a
  quality multiplier from favorites share and session length.
  Picks need a projection of 100k (60k in viral weeks).
- **Too little evidence.** Games with fewer than 4 days of visits are
  not picked: 4 days give 3 growth intervals, the minimum to judge a
  trend, and with 3 days or fewer the slope is a launch spike more
  often than a trend.

## Run it

```sh
python3 main.py <snapshot.in> <answer.out>
```

With no arguments it reads the single `.in` file under `/input` and
writes the answer to `/output`, or reads stdin and writes stdout when
there is no `/input` directory. No randomness, no clock, no network;
two runs on the same input write identical bytes. About 0.04 s per case.

## Verification

Kit checker pack on all 13 public examples: 13/13 pass, dev DCG
8.6454 (practice weeks p01-p12 sum), ex1 score 1.0. Two measured
revisions over the first recorded build (dev DCG 8.3935): a robust
spike cut (lower-half baseline + fading-tail cut, +0.171, viral week
p07 0.467 -> 0.638) and a 4-day evidence floor (+0.081, p02 0.613 ->
0.704, p07 0.638 -> 0.702, p09 0.514 -> 0.435).
