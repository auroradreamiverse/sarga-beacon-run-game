"""Generate the original two-note Beacon Run checkpoint sound."""
from array import array
from math import sin, tau
from pathlib import Path
import sys
import wave


def write_chime(target):
    rate = 48_000
    frames = array("h")
    for frequency in (659.25, 880.0):
        for index in range(int(rate * 0.15)):
            elapsed = index / rate
            attack = min(1.0, elapsed / 0.01)
            decay = (1.0 - elapsed / 0.15) ** 2
            frames.append(round(8_000 * attack * decay * sin(tau * frequency * elapsed)))
    if sys.byteorder != "little":
        frames.byteswap()
    target.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(target), "wb") as stream:
        stream.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        stream.writeframes(frames.tobytes())


if __name__ == "__main__":
    write_chime(Path(sys.argv[1]))
