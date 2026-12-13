# GoldenSquad TMR

The TechnoMagic RPG modpack for the [GoldenSquad launcher](https://github.com/izymusicall-ctrl/GoldenSquad): Minecraft 1.21.1 with NeoForge.

- `minecraft/` holds the pack's files exactly as they go into the game folder: `mods`, `config`, `defaultconfigs` and `kubejs`.
- `pack.json` lists every one of those files with its size and SHA-1. The launcher reads it, downloads only the files that are missing or changed, and checks each download against its SHA-1.

## Updating the pack

Just change the pack in the Prism Launcher instance "GoldenSquad TMR": drop a mod into `mods`, delete one, edit a config. `autopublish.py` runs in the background from login, and about 30 seconds after the last change it copies the pack here, commits and pushes. Players get the update the next time they press Play.

- It watches `mods`, `config`, `defaultconfigs` and `kubejs` of the instance. A batch of changes (copying ten mods) becomes one commit, named after the mods added and removed.
- Without network the commit waits and is pushed every 5 minutes until GitHub takes it.
- Its log is `autopublish.log`. It starts from `~/.config/autostart/goldensquad-autopublish.desktop`; `./autopublish.py --once` publishes right away and exits.

By hand, it is:

```sh
./make_pack.py
git add -A
git commit -m "Update pack"
git push
```

`make_pack.py` brings `minecraft/` in line with the instance and rewrites `pack.json`. It leaves out disabled mods (`*.disabled`), backups (`*.bak`), Prism's `mods/.index`, and files the game writes while it runs: JEI's per-world bookmarks, Ars Nouveau's search index, Simple Voice Chat's name cache. Saves, options, logs and screenshots are never part of the pack.

## What the launcher does with a player's files

- `mods` and `kubejs` always match the pack. A file the pack no longer ships, such as an old version of a mod, is deleted. That is how an update avoids two versions of one mod.
- Other files, such as configs, are replaced only when the pack changes them. If a player changes a config, the change stays until the pack ships a new version of that file.
- A file removed from the pack is removed from the player's game folder as well.
- Everything else in the game folder (saves, `options.txt`, screenshots, resource packs) is never touched.

GitHub refuses files over 100 MB, and `make_pack.py` stops if a file is that large.
