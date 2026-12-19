"""Synthesises the three Kolaa notification sounds (soft bell / marimba tones) as 16-bit mono WAV."""
import numpy as np, wave, os, sys

SR = 44100


def bell(f, dur, amp=1.0, bright=1.0):
    t = np.arange(int(SR * dur)) / SR
    # marimba/bell partials: fundamental, 4x (wood bar), 2.76x (bell) with fast decays on the highs
    parts = [(1, 1.0, 3.2), (2.0, .18 * bright, 5), (2.76, .22 * bright, 7), (4.0, .12 * bright, 10), (5.4, .05 * bright, 14)]
    y = sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-d * t) for m, a, d in parts)
    att = np.minimum(1, t / .004)
    return amp * y * att


def mix(events, total):
    out = np.zeros(int(SR * total))
    for start, sig in events:
        i = int(SR * start); out[i:i + len(sig)] += sig[:len(out) - i]
    # small room: two short echoes
    for dl, g in ((.083, .18), (.151, .10)):
        k = int(SR * dl); out[k:] += g * out[:-k].copy()
    out /= np.max(np.abs(out)) + 1e-9
    fade = np.ones_like(out); n = int(SR * .08); fade[-n:] = np.linspace(1, 0, n)
    return out * fade * .85


def save(path, y):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((y * 32767).astype('<i2').tobytes())


N = lambda name: 440 * 2 ** ((({'C': -9, 'D': -7, 'E': -5, 'F': -4, 'G': -2, 'A': 0, 'B': 2}[name[0]] + (1 if '#' in name else 0)) + 12 * (int(name[-1]) - 4)) / 12)

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'out/sounds'
    os.makedirs(out, exist_ok=True)
    # New request: bright rising "Kolaa!" arpeggio
    save(f'{out}/kolaa_chime.wav', mix([(0, bell(N('E5'), 1.2, .8)), (.12, bell(N('G#5'), 1.2, .8)), (.24, bell(N('B5'), 1.3, .9)), (.36, bell(N('E6'), 1.4, .75))], 1.6))
    # Escalation: two urgent double-knocks, slightly lower and brighter
    ev = []
    for s in (0, .55):
        ev += [(s, bell(N('A5'), .9, 1, 1.6)), (s + .13, bell(N('A5'), .9, 1, 1.6)), (s + .26, bell(N('D6'), 1.0, 1, 1.6))]
    save(f'{out}/kolaa_alert.wav', mix(ev, 1.7))
    # Closed / updates: gentle falling two-note "done"
    save(f'{out}/kolaa_soft.wav', mix([(0, bell(N('B5'), 1.0, .7, .6)), (.16, bell(N('E5'), 1.3, .7, .6))], 1.3))
    print('sounds built')
