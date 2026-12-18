#!/usr/bin/env python3
"""Copies the GoldenSquad TMR modpack out of the Prism Launcher instance into
minecraft/ and writes pack.json, the list the GoldenSquad launcher installs from.

    ./make_pack.py                 # from the default Prism instance
    ./make_pack.py /path/to/minecraft

Then commit and push, or let autopublish.py do all of it: launchers pick the
new files up the next time a player presses Play.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INSTANCE = Path.home() / ".var/app/org.prismlauncher.PrismLauncher/data/PrismLauncher/instances/GoldenSquad TMR"
GAME = INSTANCE / "minecraft"
OUTPUT = ROOT / "minecraft"
GITHUB_LIMIT = 100 * 1024 * 1024

# What the pack ships, relative to the game folder.
INCLUDE = ["mods", "config", "defaultconfigs", "kubejs"]
# The launcher keeps these folders identical to the pack: a file the pack does
# not ship (an old mod version, a removed script) is deleted from the player's
# copy. Files elsewhere (config) are only replaced when the pack changes them,
# so a player's own settings survive.
MIRROR = ["mods", "kubejs"]


class PackError(Exception):
    pass


# Written by the game while it runs, so they belong to one player's install:
# shipping them would only overwrite other players' copies, and they change
# all the time.
RUNTIME_FILES = [
    ("mods", ".index"),                         # Prism's own mod metadata
    ("config", "jei", "world"),                 # JEI bookmarks of local worlds
    ("config", "ars_nouveau", "search_index"),  # Ars Nouveau's search cache
    ("config", "voicechat", "username-cache.json"),
]


def skipped(relative: Path) -> bool:
    if any(relative.parts[: len(prefix)] == prefix for prefix in RUNTIME_FILES):
        return True
    return relative.suffix in (".disabled", ".bak", ".etag", ".lock")


def pack_files(game: Path) -> list[Path]:
    """The files of the pack, relative to the game folder."""
    files = []
    for top in INCLUDE:
        for source in sorted((game / top).rglob("*")):
            relative = source.relative_to(game)
            if source.is_file() and not skipped(relative):
                files.append(relative)
    return files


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


# Port of the account API that the gsoptimizations mod runs next to the game
# server (config/gsoptimizations/auth.json on the server, launcher_api.port).
AUTH_PORT = 25566


# Hosts that only mean "this computer": a pack that names one has no fixed
# server, so the launcher looks for it on the local network instead.
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0", ""}


def account_server(game: Path) -> dict:
    """Where the launcher logs players in: the server the pack's main menu
    joins, the host of [server] address in config/gsoptimizations-client.toml.
    Returns {"auth": url} for a real host, {"discover": port} for a local one
    (the launcher broadcasts on the LAN and the mod answers), {} without the mod."""
    config = game / "config" / "gsoptimizations-client.toml"
    if not config.is_file():
        return {}
    for line in config.read_text(encoding="utf-8").splitlines():
        key, _, value = line.strip().partition("=")
        if key.strip() == "address":
            address = value.strip().strip('"')
            host = address.rsplit(":", 1)[0] if address.count(":") == 1 else address
            if host.lower() in LOCAL_HOSTS:
                return {"discover": AUTH_PORT}
            return {"auth": f"http://{host}:{AUTH_PORT}"}
    return {}


def make_pack(game: Path | None = None) -> str:
    """Brings minecraft/ and pack.json in line with `game` (the Prism instance's
    game folder by default) and returns a summary."""
    game = game or GAME
    if not game.is_dir():
        raise PackError(f"Game folder not found: {game}")
    minecraft, neoforge = instance_versions(game.parent)
    relatives = pack_files(game)
    for relative in relatives:
        if (game / relative).stat().st_size >= GITHUB_LIMIT:
            raise PackError(f"{relative} is over GitHub's 100 MB file limit")

    # Copy only what changed; copy2 keeps the modification time to compare with.
    keep = set()
    for relative in relatives:
        source, target = game / relative, OUTPUT / relative
        keep.add(target)
        info = source.stat()
        if not target.exists() or target.stat().st_size != info.st_size or target.stat().st_mtime_ns != info.st_mtime_ns:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    if OUTPUT.exists():
        for target in sorted(OUTPUT.rglob("*"), reverse=True):
            if target.is_file() and target not in keep:
                target.unlink()
            elif target.is_dir() and not any(target.iterdir()):
                target.rmdir()

    files = [{"path": r.as_posix(), "size": (OUTPUT / r).stat().st_size, "sha1": sha1(OUTPUT / r)} for r in relatives]
    pack = {
        "name": "TechnoMagic RPG",
        "minecraft": minecraft,
        "neoforge": neoforge,
        "mirror": MIRROR,
        "files": files,
    }
    pack.update(account_server(game))
    (ROOT / "pack.json").write_text(json.dumps(pack, indent=2, ensure_ascii=False) + "\n")
    total = sum(f["size"] for f in files)
    return f"{len(files)} files, {total / 1024 / 1024:.0f} MB, Minecraft {minecraft}, NeoForge {neoforge}"


def main() -> None:
    try:
        print(make_pack(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
    except PackError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
