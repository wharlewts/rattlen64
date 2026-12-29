"""Classify blinded next_tones stereo PCM captures using only the audio.

Use 4 ms windows on a 2 ms grid. Nominal fundamentals fall on bins 2, 4
and 8. A window must have at least 55% of its AC energy in a single bin
and RMS >= 64 counts. These are empirical qualification thresholds. Both
channels must independently resolve four distinct marker/payload pairs.
This does not decode a queue address or read the order of submissions.
"""
import argparse
import array
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import wave

WINDOW = 192
HOP = 96
BINS = (500, 1000, 2000)
TABLE = {hz: tuple(complex(math.cos(angle), math.sin(angle))
                   for angle in (2 * math.pi * hz * i / 48000 for i in range(WINDOW)))
         for hz in BINS}


def frequency(samples):
    # Subtract DC power. All kernels integrate an integer number of periods.
    energy = sum(x*x for x in samples) - sum(samples)**2 / WINDOW
    if energy < WINDOW * 64**2:
        return None
    for hz, kernel in TABLE.items():
        component = sum(x*w for x, w in zip(samples, kernel, strict=True))
        if 2 * abs(component)**2 >= .55 * WINDOW * energy:
            return hz
    return None


def decode(channel):
    runs = []
    for start in range(0, len(channel) - WINDOW + 1, HOP):
        hz = frequency(channel[start:start+WINDOW])
        if hz is None:
            continue
        if runs and runs[-1][0] == hz and start == runs[-1][2] + HOP:
            runs[-1][2] = start
        else:
            runs.append([hz, start, start])
    # Reject extra sustained tones, missing markers, and truncated payloads.
    runs = [r for r in runs if r[2] - r[1] >= HOP*2]
    if len(runs) != 8 or any(not 4*HOP <= end-start <= 8*HOP for _, start, end in runs):
        raise ValueError(f"expected eight isolated 16 ms tones, got {runs[:10]}")
    for i in range(0, 8, 2):
        marker, payload = runs[i:i+2]
        if marker[0] != 500 or payload[0] not in (1000, 2000):
            raise ValueError("missing marker or payload")
        if not 6*HOP <= payload[1] - marker[1] <= 10*HOP:
            raise ValueError("payload outside marker interval")
        if i and marker[1] - runs[i-1][2] < 4*HOP:
            raise ValueError("no trial separation")
    return runs


def classify(path):
    with wave.open(str(path), "rb") as pcm:
        if (pcm.getnchannels(), pcm.getsampwidth(), pcm.getframerate()) != (2, 2, 48000):
            raise ValueError("expected 48 kHz stereo signed 16-bit PCM")
        raw = pcm.readframes(pcm.getnframes())
        if len(raw) != pcm.getnframes()*4:
            raise ValueError("truncated PCM")
    samples = array.array("h", raw)
    if sys.byteorder == "big":
        samples.byteswap()
    left, right = [decode(samples[i::2]) for i in range(2)]
    for a, b in zip(left, right, strict=True):
        if a[0] != b[0] or abs(a[1] - b[1]) > HOP:
            raise ValueError("stereo disagreement")
    return dict(pcm_sha256=sha256(raw).hexdigest(), frames=len(raw)//4,
                payload_hz=[r[0] for r in left[1::2]], left=left, right=right)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path)
    print(json.dumps(classify(parser.parse_args().wav)))
