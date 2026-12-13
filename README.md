# GoldenSquad TMR

The TechnoMagic RPG modpack for the [GoldenSquad launcher](https://github.com/izymusicall-ctrl/GoldenSquad): Minecraft 1.21.1 with NeoForge.

- `minecraft/` holds the pack's files exactly as they go into the game folder: `mods`, `config`, `defaultconfigs` and `kubejs`.
- `pack.json` lists every one of those files with its size and SHA-1. The launcher reads it, downloads only the files that are missing or changed, and checks each download against its SHA-1.

## Updating the pack

Change the pack in the Prism Launcher instance "GoldenSquad TMR", then:

```sh
./make_pack.py
git add -A
git commit -m "Update pack"
git push
```

`make_pack.py` replaces `minecraft/` with a fresh copy from the instance and rewrites `pack.json`. It leaves out disabled mods (`*.disabled`), config backups (`*.bak`) and Prism's `mods/.index`. Saves, options, logs and screenshots are never part of the pack.

## What the launcher does with a player's files

- `mods` and `kubejs` always match the pack. A file the pack no longer ships, such as an old version of a mod, is deleted. That is how an update avoids two versions of one mod.
- Other files, such as configs, are replaced only when the pack changes them. If a player changes a config, the change stays until the pack ships a new version of that file.
- A file removed from the pack is removed from the player's game folder as well.
- Everything else in the game folder (saves, `options.txt`, screenshots, resource packs) is never touched.

GitHub refuses files over 100 MB, and `make_pack.py` stops if a file is that large.
