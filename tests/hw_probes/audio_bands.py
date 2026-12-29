"""Blind source classification for jittery 48 kHz stereo capture.

Calibrated on next_tones only. The discriminator receives a recording
and the number of trials. It has no guest outputs or submission labels.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import wave

STEP = 96  # 2 ms. Bins 1, 2, 4 correspond to the three fundamentals.
KERNELS = [tuple(complex(math.cos(a), math.sin(a))
                 for a in (2 * math.pi * k * i / STEP for i in range(STEP)))
           for k in (1, 2, 4)]


def spectrum(data):
    for start in range(0, len(data) - STEP + 1, STEP):
        x = data[start:start+STEP]
        energy = sum(v*v for v in x) - sum(x)**2 / STEP
        if energy < STEP * 500**2:
            yield (0, 0, 0)
        else:
            yield tuple(abs(sum(v*w for v, w in zip(x, kernel)))**2 for kernel in KERNELS)


def trial(bands, nominal):
    # Find a local 12 ms marker near the predicted onset. The nominal
    # interval is 71.94 ms. Allow 12 ms on either side of the prediction.
    start = max(range(max(nominal-6, 0), nominal+7),
                key=lambda j: sum(row[0] for row in bands[j:j+6]))
    pre = bands[start:start+6]
    post = bands[start+6:start+22]
    marker, a, b = map(sum, zip(*pre))
    if marker <= max(a, b) or sum(m > max(x, y) for m, x, y in pre) < 3:
        raise ValueError("weak or missing marker")
    _, a, b = map(sum, zip(*post))
    if max(a, b) <= 2 * min(a, b):
        raise ValueError("ambiguous payload")
    winner = 1 if a > b else 2
    if sum(row[winner] > 0 and row[winner] == max(row) for row in post) < 4:
        raise ValueError("short payload")
    return [start, 1000 * winner, round(1000 * max(a, b) / (a + b))]


def channel(samples, count):
    bands = list(spectrum(samples))
    active = [i for i, row in enumerate(bands) if any(row)]
    if not active or active[-1] - active[0] > 36*(count-1) + 32:
        raise ValueError("unexpected recording extent")
    if active[0] + 36*(count-1) + 28 > len(bands):
        raise ValueError("truncated recording")
    return [trial(bands, active[0] + 36*i) for i in range(count)]


def classify(path, count):
    with wave.open(str(path), "rb") as pcm:
        if (pcm.getnchannels(), pcm.getsampwidth(), pcm.getframerate()) != (2, 2, 48000):
            raise ValueError("expected 48 kHz stereo signed 16-bit PCM")
        raw = pcm.readframes(pcm.getnframes())
        if len(raw) != pcm.getnframes()*4:
            raise ValueError("truncated PCM")
    samples = [v for (v,) in struct.iter_unpack("<h", raw)]
    left, right = [channel(samples[i::2], count) for i in range(2)]
    if any(a[1] != b[1] or abs(a[0]-b[0]) > 2 for a, b in zip(left, right, strict=True)):
        raise ValueError("stereo disagreement")
    return dict(pcm_sha256=sha256(raw).hexdigest(), frames=len(raw)//4,
                payload_hz=[r[1] for r in left], left=left, right=right)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path)
    parser.add_argument("count", type=int, choices=(4, 6))
    options = parser.parse_args()
    print(json.dumps(classify(options.wav, options.count)))
