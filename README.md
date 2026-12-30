# REBORN

**By DexterZoo**

> 🚧 **Work in progress.** The game starts and is playable, but there are still bugs and missing parts, and nobody has played it from start to finish yet. Anything can change from one day to the next.

**REBORN** turns *A Link to the Past* (the Game Boy Advance version) into a native Windows program, with the visuals of *The Minish Cap*, widescreen and a 3D view.

It is **not an emulator**: all of the game's code is translated to C, then compiled with an engine written for this project (window, graphics, sound, controls).

## ⚠️ No game files here

This repository contains **no ROM, no graphics, no sound, no game code and no ready-to-play executable**. It only holds the tools and the engine. You need **your own dumps** of both European cartridges:

| Game | Expected SHA-1 |
|---|---|
| *The Minish Cap* (Europe) | `cff199b36ff173fb6faf152653d1bccf87c26fb7` |
| *A Link to the Past & Four Swords* (Europe) | `3bb7f97ada7d60d8d334b271084effd1db853b32` |

Please do not ask for ROMs or share them in the issues.

## What works

- **Native program**: about 8,800 game functions translated to C.
- **Widescreen**, full screen, frame rate not limited to 60 fps.
- **Seamless world**: no more screen changes between areas, camera centred on Link.
- **Visible scenery**: x1.5 at start-up, then x2 and x3.
- **3D view** outdoors in the Light World: cliffs, round trees, cast shadows.
- **Link from *The Minish Cap*** with his swords and shields, and part of the scenery (trees, cliffs, grass, paths, house colours).
- **Anti-aliasing** x4 or x8, true blacks, sound, saves, Xbox-compatible controllers.

## What is not done yet

- [ ] 3D view in houses, dungeons and the Dark World (flat view for now)
- [ ] Real houses from *The Minish Cap* (only their colours are used)
- [ ] Dungeon and Dark World scenery
- [ ] Large eastern cliffs and Lost Woods trees, still badly drawn in places
- [ ] Characters far from Link, which pop in and out at the edges
- [ ] *Four Swords*, never started
- [ ] A complete playthrough, from start to finish

## Building the game

You need Windows 10 or 11 (64-bit), a Direct3D 11 graphics card, Python 3 and Visual Studio with the C++ tools. No Python packages to install.

You also need two public projects, to download separately:

- [Project Picori](https://github.com/999sian/tmc): only used to give names to the extracted graphics;
- [SpriteSomething](https://github.com/Artheau/SpriteSomething): the file `resources/app/snes/zelda3/link/manifests/animations.json`, which describes Link's poses.

```
python refaire.py minishcap_eu.gba alttp_four_swords_eu.gba path\to\tmc path\to\animations.json
```

The game is then in `jeu/`. Run `zelda.exe`. The original ROMs are only read, and the save file `jeu.gba.sav` is never touched.

## Controls

| Keyboard | Game |
|---|---|
| Arrow keys | move |
| X / C | A (talk, lift) / B (sword) |
| Q / S | L / R |
| Enter / Backspace | START / SELECT |

| Key | Setting |
|---|---|
| F6 | anti-aliasing x4, x8 or off |
| F7 / F8 | 3D view / shadows |
| F9 or mouse wheel | visible scenery x1.5, x2 or x3 |
| F11 or Alt+Enter | full screen |
| F12 | screenshot |
| Tab (hold) | speeds up the game |

## How it works

1. **`outils/`** (tools) reads both cartridges, extracts the graphics of *The Minish Cap* and places them in the data of *A Link to the Past*, keeping the original collisions.
2. **`port/traduire.py`** translates the cartridge's ARM and Thumb code to C (written to `port/gen/`, never published).
3. **`port/src/`** is the engine:

| File | Role |
|---|---|
| `machine.c` | memory, timers, interrupts, saves |
| `son.c` | sound |
| `monde.c` | maps of the 128 areas |
| `rendu.c` | picture rebuilt at the size of the window |
| `relief.c` | world heights, worked out from the drawings |
| `trois_d.c` | 3D rendering and shadows |
| `fenetre.c` | window, controls, settings |

Addresses, findings and pitfalls are in [NOTES.md](NOTES.md), the project's working notebook. The notebook, the code comments and the names in the code are in French.

### Tests

Run these from `port/`, once the game is built:

- `python -I hasard.py`: eight randomly played games;
- `python -I entrees.py 500`: goes through the game's 133 entrances;
- `zelda.exe ..\essais\alttp_minish_essai6.gba --essai essais\trous0.txt` (then 1 to 3), followed by `python -I compte_trous.py`: looks for holes in the 3D view.

## Thanks

- [zeldaret/tmc](https://github.com/zeldaret/tmc) and [Project Picori](https://github.com/999sian/tmc), for their documentation of *The Minish Cap*
- [snesrev/zelda3](https://github.com/snesrev/zelda3), for documenting how Link is drawn
- [SpriteSomething](https://github.com/Artheau/SpriteSomething), for the description of the poses

## Legal

A free, unofficial fan project by DexterZoo, not affiliated with Nintendo or Capcom. *The Legend of Zelda* and its characters belong to their respective owners. No licence has been chosen yet for the code in this repository.
