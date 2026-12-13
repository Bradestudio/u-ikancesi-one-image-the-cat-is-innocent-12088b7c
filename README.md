# One Image: The Cat Is Innocent

[![make.fun · u-ikancesi-one-image-the-cat-is-innocent-12088b7c](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![rank](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/Bradestudio/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/rank.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![reward](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/Bradestudio/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/reward.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)

An entry for the make.fun "One Image: The Cat Is Innocent" bounty
(`u-ikancesi-one-image-the-cat-is-innocent-12088b7c`).

An orange tabby sits bolt upright, halo tilted, eyes huge and blameless.
Beside it: a tipped-over paint can, a blue puddle, a trail of blue
pawprints -- and one front paw that is, coincidentally, bright blue.
The cat has no comment.

## How it works

`main.py` is a self-contained Python 3 program using only the standard
library. It draws the single-frame illustration with its own tiny
rasterizer (scanline polygon fill, ellipses, thick polylines) at 2x
resolution, box-downsamples for anti-aliasing, and encodes the PNG with
`zlib` + `struct`. No network, no third-party packages, deterministic.

```sh
python3 main.py            # writes /output/entry.png (1024x1024)
python3 main.py out.png    # or a path of your choice
```
