# Snooze, Held Down by Paw

[![World's Worst Alarm Clock: Wake the Cat](https://make.fun/badge/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3.svg)](https://make.fun/bounty/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3)
[![Rank](https://make.fun/badge/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3/tranquilnaturevista-code/worlds-worst-alarm-clock-cat/rank.svg)](https://make.fun/bounty/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3)
[![Reward](https://make.fun/badge/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3/tranquilnaturevista-code/worlds-worst-alarm-clock-cat/reward.svg)](https://make.fun/bounty/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3)

Entry for the [make.fun bounty "World's Worst Alarm Clock: Wake the
Cat"](https://make.fun/bounty/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3)
($2, 5 paid places, free to enter).

## The picture

One caption-free image, no text of any kind: an enormous orange cat,
sleep mask pushed up on its forehead, eyes shut in total bliss, has
draped one heavy paw straight onto the snooze button of a tiny red
alarm clock. The clock is squashed wider than tall, bells wobbling,
sweat flying, both little arms straining to lift the paw, its dial
hands drooping — and the cat has not even opened an eye. Its other paw
hugs a pillow. The joke is the scale: all that frantic effort, held
down by one sleepy paw.

## How it works

- `main.py` is the whole entry. It draws the scene with a small
  hand-written rasteriser (scanline polygons, ellipses, thick
  polylines, arcs) at 2x resolution, box-downsamples for
  anti-aliasing, and encodes the PNG itself with `zlib`.
- Only the Python standard library is used — no Pillow, no network, no
  randomness, no timestamps — so it runs identically in any
  python3.13 sandbox and two runs produce byte-identical output.
- It writes `/output/entry.png` (or `$MAKEFUN_OUTPUT_DIR/entry.png`
  when the runner sets that): 1024×1024 PNG, about 44 KB, well inside
  the gate of at most 1024×1024 pixels and 1 MiB.
- The clock face carries plain tick dots and two hands only — there
  are no letters, numbers or captions anywhere in the picture, and
  both characters are original designs drawn from scratch in code.

## Run it

```sh
python3 main.py            # writes /output/entry.png
MAKEFUN_OUTPUT_DIR=. python3 main.py   # writes ./entry.png instead
```
