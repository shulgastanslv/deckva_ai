"""Side A — original 120 BPM electronic score and picture-synced sound design."""
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io.wavfile import write

from timing import SECONDS, PICKUP, QUARTER, TAPS, SEND, RENAME, CUTS

SR = 48000
N = SECONDS*SR
TAU = 2*np.pi
OUTPUT = Path(__file__).with_name("Side-A.wav")


def clock(seconds):
    return np.arange(round(seconds*SR))/SR


def envelope(t, attack, decay, release=.022):
    return -np.expm1(-t/attack)*np.exp(-t/decay)*np.minimum(1, (t[-1]-t)/release)


def pitch(midi):
    return 440*2**((midi-69)/12)


def bass(key, length, bend=0):
    t = clock(length)
    phase = TAU*np.cumsum(pitch(key+bend*np.exp(-t*31)))/SR
    attack = np.exp(-t*15)
    mid = np.sin(2*phase+(.41+.66*attack)*np.sin(phase))
    note = .88*np.sin(phase)+.37*mid+.21*np.sin(3*phase)*np.exp(-3*t)
    return np.tanh(1.3*note)*envelope(t, .007, .85, .045)


def glass(key, seconds, bright=1):
    """Short, pitched mallet with the upper partials fading before the body."""
    t = clock(seconds)
    phase = TAU*pitch(key)*t
    hit = bright*np.exp(-t*19)*np.sin(2.008*phase)
    tone = np.sin(phase+hit)+.2*np.sin(2*phase)+.11*np.sin(3.98*phase)*np.exp(-t*10)
    return tone*envelope(t, .002, .235, .07)


def pad(key, length, detune):
    t = clock(length)
    p = TAU*pitch(key)*detune*t
    tone = sum(np.sin(k*p)/k**1.65 for k in range(1, 6))
    return tone*envelope(t, .075, 2.1, .25)


def compose():
    rng = np.random.default_rng(2026)
    drums, low, music, fx = [np.zeros((N, 2)) for _ in range(4)]

    def add(bus, at, sound, gain, pan=0):
        start = round(at*SR)
        size = min(len(sound), N-start)
        if size > 0:
            bus[start:start+size] += sound[:size, None]*gain*np.sqrt([1-pan, 1+pan])

    def noise(t, band):
        sos = signal.butter(2, band, btype="bandpass", output="sos", fs=SR)
        return signal.sosfilt(sos, rng.standard_normal(len(t)))

    # The reference has a four-on-the-floor pulse, with space for the
    # title, the lens, the long card transition and the export sequence.
    t = clock(.39)
    phase = TAU*(49*t+2.5*(1-np.exp(-t*54))+.26*(1-np.exp(-t*285)))
    kick = np.tanh(1.75*np.sin(phase))*envelope(t, .0007, .122, .06)
    kick += .23*noise(t, [1150, 5300])*envelope(t, .00035, .009)
    clap = np.sin(TAU*198*t)*envelope(t, .001, .04)*.59
    for delay, decay in ((0, .007), (.009, .008), (.021, .057)):
        clap += noise(t, [990, 8100])*envelope(np.maximum(t-delay, 0), .0005, decay)
    pump = 1-.74*np.exp(-t*13)
    duck = np.ones(N)
    kicks = {*range(8, 17), 18, 20, *range(24, 28), 32, 33, 35, *range(37, 44),
             *range(48, 58)}
    for n in range(60):
        at = PICKUP+n*QUARTER
        if n in kicks:
            add(drums, at, kick, .76)
            idx = round(at*SR)
            duck[idx:idx+len(pump)] *= pump
        if n < 8 or n >= 58 or n in (21, 22, 23, 28, 29, 30, 31, 44, 45, 46, 47):
            continue
        if n % 2:
            add(drums, at+.009, clap, .276, -.08)
        for off, gain, decay in ((.25, .147, .055), (.383, .048, .018)):
            hat = noise(t, [6800, 15700])*envelope(t, .001, decay)
            add(drums, at+off, hat, gain*rng.uniform(.83, 1.04), rng.uniform(-.52, .52))

    # Fifteen two-second bars. The bass drops out under typing and returns
    # with the grid of photographs. A short tail answers the final logo.
    harmony = [(29, (53, 56, 60, 67)), (25, (53, 56, 60, 65)),
               (32, (51, 55, 60, 67)), (27, (51, 55, 58, 65))]
    for bar, idx in enumerate((0, 3, 0, 0, 1, 3, 0, 2, 1, 0, 0, 3, 1, 3, 0)):
        root, chord = harmony[idx]
        at = PICKUP+bar*2
        sparse = bar in (0, 1, 5, 7, 11)
        for i, key in enumerate(chord):
            pan = (i-1.5)*.46
            add(music, at, pad(key, 1.98, 1+.004*pan), .032 if sparse else .053, pan)
        if not sparse:
            notes = [(0, 0, .69), (.75, 12, .21), (1, 0, .46), (1.54, 7, .38)]
            if bar % 2:
                notes = [(0, 0, .96), (1, 0, .28), (1.34, 12, .15), (1.54, 0, .4)]
            if bar == 14:
                notes = [(0, 0, .96)]
            for off, shift, length in notes:
                add(low, at+off, bass(root+shift, length, 4 if not off else 0), .46)
        elif bar in (5, 7):
            add(low, at, bass(root, .72, 7), .28)

    # Melodic signature, with quieter answers in stereo on dotted eighths.
    motif = ((0, 72), (.75, 68), (1.5, 67), (2, 65), (3.25, 63), (3.5, 68))
    for start in (0, 4, 8, 12, 16, 20, 24, 28):
        for n, (off, key) in enumerate(motif):
            if start in (8, 12, 20, 28) and off >= 2:
                break
            if start == 0 and off > 1:
                continue
            sound = glass(key-12 if start in (8, 16, 24) else key, .94, .84)
            at = PICKUP+start+off
            add(music, at, sound, .175 if not n else .122, .13*(-1)**n)
            add(music, at+.375, sound, .039, -.7*(-1)**n)
            add(music, at+.75, sound, .018, .68*(-1)**n)
    for at, key in ((1.6, 53), (2.1, 60), (2.6, 63), (3.1, 65), (3.6, 67),
                    (11.1, 58), (11.48, 65), (11.72, 67), (15.1, 65), (15.35, 72),
                    (22.35, 63), (23.6, 67), (23.85, 72), (29.1, 77)):
        add(music, at, glass(key, .91, .44), .19)

    # Key taps, confirmation clicks, lens travel and soft directional cuts.
    for n, at in enumerate(TAPS):
        tap = noise(t, [740, 4800])+.62*np.sin(TAU*rng.uniform(410, 790)*t)
        add(fx, at, tap*envelope(t, .0005, .006), rng.uniform(.032, .085), .15*(-1)**n)
    for at in (SEND, RENAME, 21.99, 22.61, 24.59):
        add(fx, at, noise(t, [800, 6800])*envelope(t, .00035, .015), .34)
        add(fx, at+.024, glass(75, .19), .113)
    for i, at in enumerate(CUTS):
        big = at in (4.1, 12.1, 16.1, 24.6, 28.1)
        span = .74 if big else .28
        u = clock(span*1.6)
        motion = np.exp(-((u-span)/(span*.34))**2)
        air = noise(u, [380, 7300])*motion
        for ch in (-1, 1):
            add(fx, at-span+.036*ch*(-1)**i, air, .085 if big else .041, .8*ch)
    for at in (1.1, 4.1, 8.1, 13.6, 15.1, 18.6, 24.1, 28.1):
        u = clock(.74)
        boom = np.sin(TAU*(42*u+4*(1-np.exp(-u*24))))*envelope(u, .004, .215)
        add(fx, at, boom, .19 if at == 4.1 else .27)
    for at in (0, 14.1, 16.12, 24.6, 28.1):
        for i in range(7):
            tick = noise(t, [1800, 9000])*envelope(t, .0006, .015)
            add(fx, at+.046*i, tick, .084, rng.uniform(-.94, .94))

    for ch in range(2):
        u = clock(1.64)
        ir = noise(u, [260, 7000])*envelope(u, .026, .37)
        ir[:1200] = 0
        ir /= np.linalg.norm(ir)
        music[:, ch] += .135*signal.fftconvolve(music[:, ch], ir)[:N]
    mix = drums+fx+low*duck[:, None]+music*(.56+.44*duck[:, None])
    mix = signal.sosfilt(signal.butter(2, 28, "highpass", fs=SR, output="sos"), mix, axis=0)
    mix = np.tanh(mix*1.33)
    mix[-19200:] *= np.cos(np.linspace(0, np.pi/2, 19200))[:, None]**2
    mix *= .765/np.max(np.abs(mix))
    write(OUTPUT, SR, (mix*32767).round().astype(np.int16))


if __name__ == "__main__":
    compose()
