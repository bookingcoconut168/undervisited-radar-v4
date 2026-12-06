#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games under 25k visits most likely
to pass 100k visits within 30 days.

Simple, deterministic forecaster (Python standard library only):
- week-kind gate from the median day-14/day-1 drift of established games
  (drift under 0.83 means a no-breakout week: output nothing)
- spike cut: a day far above the baseline (2.7x the median of the lower
  half of the nonzero values) and a sharp jump from the day before is
  replaced by the baseline, and so is every following day above the cap:
  a spike is an event that fades within days, and its decaying tail is
  part of it. Gradual growth is never cut.
- per-game log-growth projection over 30 days from the whole-series
  log slope and the mean of the last 3 days, quality-weighted by the
  share of visits that became favorites and by session length
- a game needs at least 4 days with visits to be scored: 4 days give 3
  growth intervals, the minimum to judge a trend; younger launches are
  too noisy to extrapolate

Reads one snapshot (JSON) and writes {"ranked": [...]} with at most 10
eligible game ids, likeliest first. No randomness, no clock, no network.
"""

import json
import math
import os
import statistics
import sys

MAX_VISITS = 25000
BREAKOUT = 100000
HORIZON = 30
SPIKE = 2.7
GROWTH_CAP = 0.10


def clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def spike_cut(series):
    """Replace spike days with the series baseline. A day counts as a spike
    when it is far above the baseline AND a sharp jump from the day before
    (more than 3x the previous kept level): a one-day explosion, whether
    mid-series or at the very end. Genuine growth rises gradually
    (day-over-day jumps under ~2.3x on the practice data), so it is never
    cut. Two details matter. First, the baseline is the median of the
    LOWER HALF of the nonzero values, not the plain median: a spike that
    occupies half the window inflates the plain median until its own
    decaying tail sits under the cap and survives. Second, a spike is an
    event, not a day: once a day is cut, every following day above the cap
    is cut too (the fading tail), until one falls back to the cap. Days
    are walked left to right and each cut feeds the next day's
    comparison, so a burst decaying over several days is cut day by day."""
    nonzero = sorted(v for v in series if v > 0)
    if not nonzero:
        return list(series)
    half = nonzero[: max(1, len(nonzero) // 2)]
    base = statistics.median(half)
    if base <= 0:
        return list(series)
    cap = SPIKE * base
    out = []
    prev = 0
    in_spike = False
    for v in series:
        if v > cap and (in_spike or (prev > 0 and v > 3 * prev)):
            out.append(base)
            prev = base
            in_spike = True
        else:
            out.append(v)
            prev = v
            if v <= cap:
                in_spike = False
    return out


def log_slope(series):
    """Daily log-growth rate from a least-squares fit on log(count + 1),
    over the days with visits. Zero when there are fewer than 2 points."""
    pts = [(i, math.log(v + 1.0)) for i, v in enumerate(series) if v > 0]
    if len(pts) < 2:
        return 0.0
    n = len(pts)
    sx = sum(p[0] for p in pts)
    sy = sum(p[1] for p in pts)
    sxx = sum(p[0] * p[0] for p in pts)
    sxy = sum(p[0] * p[1] for p in pts)
    denom = n * sxx - sx * sx
    if denom == 0:
        return 0.0
    return (n * sxy - sx * sy) / denom


def quality(game):
    """Staying power: favorites share times session length, clipped."""
    visits = game["visits"]
    fav = (game["favorites"] / visits) if visits > 0 else 0.0
    sess = game["avg_session_min"]
    return clip(fav / 0.05, 0.4, 2.0) * clip(sess / 14.0, 0.5, 1.6)


def score_game(game):
    """Ranking score for one eligible game, or None when it has too little
    evidence to judge. A game needs at least 4 days with visits: 4 days
    give 3 growth intervals, the minimum to judge a trend, and on the
    practice data the 4-day launches that break out outnumber the ones
    that do not when scored this way. With 3 days or fewer the slope is a
    launch spike more often than a trend, so those games are not picked.
    The recent level is the mean of the last 3 days and growth is the
    whole-series log slope."""
    series = spike_cut(game["daily_visits"])
    nonzero = [v for v in series if v > 0]
    if len(nonzero) < 4:
        return None
    rate = sum(series[-3:]) / len(series[-3:])
    if rate <= 0:
        return None
    q = quality(game)
    growth = clip(log_slope(series), 0.0, GROWTH_CAP)
    total = game["visits"]
    term = rate
    for _ in range(HORIZON):
        term *= 1.0 + growth
        total += term
    return total * (0.6 + 0.4 * q)


def rank(snapshot):
    games = snapshot.get("games", [])
    eligible = [g for g in games if g["visits"] < MAX_VISITS]
    established = [g for g in games if g["visits"] >= MAX_VISITS]
    drifts = []
    for g in established:
        daily = g["daily_visits"]
        if daily and daily[0] > 0:
            drifts.append(daily[-1] / daily[0])
    drift = statistics.median(drifts) if drifts else 1.0
    # No-breakout weeks drift lowest on the practice set (max 0.78) while
    # the weakest breakout week sits at 0.89; 0.83 splits the gap.
    if drift < 0.83:
        return []
    # Viral weeks drift near 1.5 on the practice set, normal weeks near
    # 1.0; 1.25 splits the gap. A viral week holds 11-18 breakouts, so it
    # takes the full 10 picks at a lower bar; other weeks take fewer.
    if drift >= 1.25:
        cap = 10
        bar = 60000
    elif drift >= 1.0:
        cap = 6
        bar = BREAKOUT
    else:
        cap = 3
        bar = BREAKOUT
    scored = []
    for g in eligible:
        s = score_game(g)
        if s is not None and s >= bar:
            scored.append((s, g["id"]))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [gid for _, gid in scored[:cap]]


def main(argv):
    if len(argv) >= 3:
        in_path, out_path = argv[1], argv[2]
    elif os.path.isdir("/input"):
        ins = sorted(f for f in os.listdir("/input") if f.endswith(".in"))
        if ins:
            in_path = os.path.join("/input", ins[0])
            out_path = os.path.join("/output", ins[0][:-3] + ".out")
        else:
            in_path = out_path = None
    else:
        in_path = out_path = None
    if in_path is None:
        ranked = rank(json.load(sys.stdin))
        json.dump({"ranked": ranked}, sys.stdout)
        sys.stdout.write("\n")
        return
    with open(in_path, "r", encoding="utf-8") as fh:
        snap = json.load(fh)
    ranked = rank(snap)
    if out_path:
        parent = os.path.dirname(out_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump({"ranked": ranked}, fh)
            fh.write("\n")


if __name__ == "__main__":
    main(sys.argv)
