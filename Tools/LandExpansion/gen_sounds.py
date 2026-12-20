"""Synthesises the land expansion sounds as 16-bit mono WAV files (plain Python, no Unreal).

  S_LandCoin     short bright tick for each deposit on the pad
  S_LandKaChing  register "ka-ching" when the land is paid
  S_LandRise     bubbly water whoosh as a tile breaks the surface
  S_LandPop      thud + wooden bloop when a tile lands (pitched up per tile in game)
  S_LandThud     heavy earthy thump when a plot drops on the new land
  S_LandFanfare  marimba arpeggio and sparkles once the whole land is in place

Usage: python gen_sounds.py  -> writes Intermediate/LandSounds/*.wav (imported by create_assets.py)
"""
import math
import os
import random
import struct
import wave

RATE = 44100
OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                                       "Intermediate", "LandSounds"))
TAU = 2 * math.pi


def buf(seconds):
    return [0.0] * int(seconds * RATE)


def add_tone(b, start, freq, dur, amp, decay, attack=0.002, sweep_to=None, partials=((1.0, 1.0),)):
    """Sine (with optional partials) starting at `start` s, exponential decay `decay` s,
    linear pitch sweep to sweep_to over dur."""
    i0 = int(start * RATE)
    n = int(dur * RATE)
    phases = [0.0] * len(partials)
    for i in range(n):
        if i0 + i >= len(b):
            break
        t = i / RATE
        f = freq if sweep_to is None else freq + (sweep_to - freq) * min(1.0, t / dur)
        env = min(1.0, t / attack) * math.exp(-t / decay)
        s = 0.0
        for k, (mul, pa) in enumerate(partials):
            phases[k] += TAU * f * mul / RATE
            s += pa * math.sin(phases[k])
        b[i0 + i] += amp * env * s


def add_noise(b, start, dur, amp, decay, attack=0.002, lp=0.2, hp=0.0, swell=False, seed=1):
    """Filtered noise burst. lp/hp: one-pole coefficients (0..1, higher = brighter)."""
    rng = random.Random(seed)
    i0 = int(start * RATE)
    n = int(dur * RATE)
    low = 0.0
    low2 = 0.0
    for i in range(n):
        if i0 + i >= len(b):
            break
        t = i / RATE
        x = rng.uniform(-1, 1)
        c = lp(t / dur) if callable(lp) else lp
        low += c * (x - low)
        low2 += hp * (low - low2)
        y = low - low2
        if swell:
            env = math.sin(math.pi * min(1.0, t / dur)) ** 1.5
        else:
            env = min(1.0, t / attack) * math.exp(-t / decay)
        b[i0 + i] += amp * env * y


def write(name, b, gain=0.9):
    peak = max(1e-6, max(abs(s) for s in b))
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name + ".wav")
    # short fade out so no click at the end
    fade = int(0.01 * RATE)
    for i in range(fade):
        b[-1 - i] *= i / fade
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s / peak * gain)) * 32767)) for s in b))
    print("wrote", path)


BELL = ((1.0, 1.0), (2.76, 0.35), (5.4, 0.12))       # bright metallic partials
MARIMBA = ((1.0, 1.0), (3.93, 0.28), (9.2, 0.05))    # wooden bar partials


def coin():
    b = buf(0.14)
    add_tone(b, 0.0, 2093, 0.14, 0.7, 0.035, partials=BELL)
    add_tone(b, 0.0, 3136, 0.12, 0.35, 0.025)
    add_noise(b, 0.0, 0.01, 0.25, 0.004, lp=0.9, hp=0.5)
    write("S_LandCoin", b, 0.6)


def ka_ching():
    b = buf(1.1)
    add_noise(b, 0.0, 0.05, 0.6, 0.015, lp=0.7, hp=0.3, seed=3)          # "ka": the drawer
    add_tone(b, 0.0, 180, 0.06, 0.35, 0.02, sweep_to=120)
    for k, f in enumerate((1568, 2093, 2637, 3136)):                      # "ching": the bell
        add_tone(b, 0.07 + 0.015 * k, f, 1.0, 0.45, 0.35, partials=BELL)
    for k in range(10):                                                    # shimmer
        add_tone(b, 0.12 + 0.05 * k, 3500 + 300 * ((k * 7) % 5), 0.12, 0.08, 0.04)
    write("S_LandKaChing", b, 0.85)


def rise():
    b = buf(0.55)
    add_noise(b, 0.0, 0.55, 0.8, 0.2, lp=lambda p: 0.03 + 0.25 * p, swell=True, seed=7)   # water whoosh
    rng = random.Random(11)
    for k in range(7):                                                     # bubbles
        f = rng.uniform(350, 650)
        add_tone(b, 0.05 + k * 0.06 + rng.uniform(0, 0.03), f, 0.05, 0.22, 0.02, sweep_to=f * 2.2)
    write("S_LandRise", b, 0.55)


def pop():
    b = buf(0.45)
    add_tone(b, 0.0, 120, 0.2, 0.9, 0.08, sweep_to=50)                    # thud
    add_tone(b, 0.0, 523, 0.4, 0.6, 0.16, sweep_to=540, partials=MARIMBA)  # wooden bloop (C5)
    add_tone(b, 0.0, 300, 0.05, 0.3, 0.02, sweep_to=700)                   # quick upward blip
    add_noise(b, 0.0, 0.06, 0.35, 0.02, lp=0.35, seed=5)                   # grass crunch
    write("S_LandPop", b, 0.8)


def thud():
    b = buf(0.6)
    add_tone(b, 0.0, 95, 0.35, 1.0, 0.12, sweep_to=40)
    add_noise(b, 0.0, 0.25, 0.6, 0.07, lp=0.12, seed=9)                    # dirt
    add_tone(b, 0.02, 392, 0.4, 0.35, 0.14, partials=MARIMBA)              # G4 knock
    write("S_LandThud", b, 0.85)


def fanfare():
    b = buf(2.0)
    notes = (523.25, 659.25, 783.99, 1046.5, 1318.5)                      # C E G C E
    for k, f in enumerate(notes):
        add_tone(b, 0.085 * k, f, 1.5, 0.5, 0.35 if k < 4 else 0.7, partials=MARIMBA)
    for f in (523.25, 783.99, 1046.5):                                     # held chord
        add_tone(b, 0.42, f, 1.5, 0.22, 0.6, attack=0.03, partials=BELL)
    rng = random.Random(21)
    for k in range(16):                                                    # sparkles
        add_tone(b, 0.35 + k * 0.06 + rng.uniform(0, 0.03), rng.uniform(2800, 5200), 0.1, 0.07, 0.03)
    write("S_LandFanfare", b, 0.8)


if __name__ == "__main__":
    coin()
    ka_ching()
    rise()
    pop()
    thud()
    fanfare()
