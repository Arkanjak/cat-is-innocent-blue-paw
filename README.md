# One Image: The Cat Is Innocent


[![make.fun · u-ikancesi-one-image-the-cat-is-innocent-12088b7c](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![rank](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/Arkanjak/cat-is-innocent-blue-paw/rank.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![reward](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/Arkanjak/cat-is-innocent-blue-paw/reward.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
A single-frame visual gag drawn entirely in code: a big orange tabby sits
primly upright with its front paws together, wide eyes gazing up and away,
and a tiny tilted halo — the picture of innocence. Beside it lies the
evidence: a shattered cobalt-blue vase in a glossy puddle of blue paint, and
a trail of bright blue pawprints leading diagonally across the floor
straight to the cat, where one front paw is unmistakably bright blue. No
caption needed; the paw is the smoking gun.

## How to run

```sh
python3 -P -s main.py
```

Python 3.13, standard library only, no network. The program renders the
scene with a small built-in rasterizer (supersampled 2x for anti-aliasing)
and writes a 1024x1024 PNG to `/output/entry.png` (falling back to
`entry.png` beside `main.py` if `/output` is not writable).
