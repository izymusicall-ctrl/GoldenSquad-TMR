#!/usr/bin/env python3
"""Copies the GoldenSquad TMR modpack out of the Prism Launcher instance into
minecraft/ and writes pack.json, the list the GoldenSquad launcher installs from.

    ./make_pack.py                 # from the default Prism instance
    ./make_pack.py /path/to/minecraft

Then commit and push: launchers pick the new files up the next time a player
presses Play.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INSTANCE = Path.home() / ".var/app/org.prismlauncher.PrismLauncher/data/PrismLauncher/instances/GoldenSquad TMR"
OUTPUT = ROOT / "minecraft"

# What the pack ships, relative to the game folder.
INCLUDE = ["mods", "config", "defaultconfigs", "kubejs"]
# The launcher keeps these folders identical to the pack: a file the pack does
# not ship (an old mod version, a removed script) is deleted from the player's
# copy. Files elsewhere (config) are only replaced when the pack changes them,
# so a player's own settings survive.
MIRROR = ["mods", "kubejs"]


def skipped(relative: Path) -> bool:
    if relative.parts[:2] == ("mods", ".index"):  # Prism's own mod metadata
        return True
    return relative.suffix in (".disabled", ".bak")


def sha1(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def instance_versions(instance: Path) -> tuple[str, str]:
    components = json.loads((instance / "mmc-pack.json").read_text())["components"]
    versions = {c["uid"]: c["version"] for c in components}
    return versions["net.minecraft"], versions["net.neoforged"]


def main() -> None:
    game = Path(sys.argv[1]) if len(sys.argv) > 1 else INSTANCE / "minecraft"
    if not game.is_dir():
        sys.exit(f"Game folder not found: {game}")
    minecraft, neoforge = instance_versions(game.parent)

    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    files = []
    for top in INCLUDE:
        for source in sorted((game / top).rglob("*")):
            relative = source.relative_to(game)
            if not source.is_file() or skipped(relative):
                continue
            target = OUTPUT / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            size = target.stat().st_size
            if size >= 100 * 1024 * 1024:
                sys.exit(f"{relative} is over GitHub's 100 MB file limit")
            files.append({"path": relative.as_posix(), "size": size, "sha1": sha1(target)})

    pack = {
        "name": "TechnoMagic RPG",
        "minecraft": minecraft,
        "neoforge": neoforge,
        "mirror": MIRROR,
        "files": files,
    }
    (ROOT / "pack.json").write_text(json.dumps(pack, indent=2, ensure_ascii=False) + "\n")
    total = sum(f["size"] for f in files)
    print(f"{len(files)} files, {total / 1024 / 1024:.0f} MB, Minecraft {minecraft}, NeoForge {neoforge}")


if __name__ == "__main__":
    main()
