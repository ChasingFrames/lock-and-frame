"""Where a pause may be cut into a take: the middle of the nearest real silence, never inside a word."""


def quiet_point(pcm, rate, lo, hi, floor=600):
    """Middle of the longest stretch between lo and hi (samples) that stays under `floor`; else the quietest spot."""
    win = int(0.01 * rate)
    lo, hi = max(lo, 0), min(hi, len(pcm) - win)
    peaks = [(max(map(abs, pcm[s:s + win])), s) for s in range(lo, max(hi, lo + 1), win)]
    best, run = [], []
    for peak, s in peaks:
        run = run + [s] if peak < floor else []
        if len(run) > len(best):
            best = run
    return (best[len(best) // 2] if best else min(peaks)[1]) + win // 2
