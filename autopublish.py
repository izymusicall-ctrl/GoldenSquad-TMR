#!/usr/bin/env python3
"""Publishes the pack whenever the Prism instance changes.

Watches the instance's mods, config, defaultconfigs and kubejs. Once a change
has settled (nothing else changed for a while, so copying a batch of mods
publishes once), it runs make_pack, commits and pushes. Players get the change
the next time they press Play.

    ./autopublish.py          # keep watching; started at login by the autostart entry
    ./autopublish.py --once   # publish now if anything changed, then exit

The log is autopublish.log beside this file.
"""
import fcntl
import importlib
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

import make_pack

POLL_SECONDS = 10
SETTLE_SECONDS = 30
PUSH_RETRY_SECONDS = 300
LOG = make_pack.ROOT / "autopublish.log"
# Never wait for a password: the SSH key has none, and a prompt would hang.
GIT_ENV = {**os.environ, "GIT_SSH_COMMAND": "ssh -o BatchMode=yes", "GIT_TERMINAL_PROMPT": "0"}


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], cwd=make_pack.ROOT, env=GIT_ENV, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def fingerprint() -> tuple:
    """Changes whenever a pack file is added, removed or modified."""
    game = make_pack.GAME
    entries = []
    for relative in make_pack.pack_files(game):
        try:
            info = (game / relative).stat()
        except FileNotFoundError:  # removed while listing
            continue
        entries.append((relative.as_posix(), info.st_size, info.st_mtime_ns))
    return tuple(entries)


def commit_message() -> str:
    changes = [line.split("\t") for line in git("diff", "--cached", "--name-status", "--", "minecraft").splitlines()]
    added = [path for status, *paths in changes if status == "A" for path in paths]
    removed = [path for status, *paths in changes if status == "D" for path in paths]
    changed = [paths[-1] for status, *paths in changes if status not in ("A", "D")]
    mods = lambda paths: [p.removeprefix("minecraft/mods/") for p in paths if p.startswith("minecraft/mods/")]
    parts = []
    if mods(added):
        parts.append(f"add {', '.join(mods(added))}")
    if mods(removed):
        parts.append(f"remove {', '.join(mods(removed))}")
    others = len(added) + len(removed) + len(changed) - len(mods(added)) - len(mods(removed))
    if others:
        parts.append(f"{others} other file{'s' if others != 1 else ''}")
    title = "Pack: " + "; ".join(parts) if parts else "Pack: update"
    if len(title) > 100:
        title = title[:97] + "..."
    body = "\n".join(f"{status} {paths[-1].removeprefix('minecraft/')}" for status, *paths in changes[:60])
    if len(changes) > 60:
        body += f"\n... and {len(changes) - 60} more"
    return f"{title}\n\n{body}\n"


def commit() -> None:
    # Picks up edits to make_pack.py without restarting the watcher.
    importlib.reload(make_pack)
    summary = make_pack.make_pack()
    git("add", "-A", "minecraft", "pack.json")
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=make_pack.ROOT).returncode == 0:
        logging.info("Nothing to publish: the pack already matches the instance")
        return
    message = commit_message()
    git("commit", "-q", "-m", message)
    logging.info("Committed %s (%s)", message.splitlines()[0], summary)


def push() -> None:
    """Pushes commits GitHub does not have yet."""
    if git("rev-list", "--count", "@{upstream}..HEAD").strip() != "0":
        git("push", "-q", "origin", "HEAD")
        logging.info("Pushed to GitHub")


def publish() -> None:
    commit()
    push()


def watch() -> None:
    committed = None  # fingerprint of the last commit; None checks once at start
    seen, seen_at = fingerprint(), time.monotonic()
    pushed_at = 0.0
    while True:
        current = fingerprint()
        if current != seen:
            seen, seen_at = current, time.monotonic()
        elif current != committed and time.monotonic() - seen_at >= SETTLE_SECONDS:
            # A pack that cannot be made (a file over GitHub's limit) waits for the next change.
            committed = current
            try:
                commit()
                pushed_at = 0.0
            except (make_pack.PackError, RuntimeError, OSError) as error:
                logging.error("Could not update the pack: %s", error)
        # Without network the commits wait here and go out once it is back.
        if time.monotonic() - pushed_at >= PUSH_RETRY_SECONDS:
            pushed_at = time.monotonic()
            try:
                push()
            except RuntimeError as error:
                logging.warning("Push failed, retrying in %d minutes: %s", PUSH_RETRY_SECONDS // 60, error)
        time.sleep(POLL_SECONDS)


def main() -> None:
    logging.basicConfig(filename=LOG, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # One watcher at a time, however often it is started.
    lock = open(make_pack.ROOT / ".git" / "autopublish.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("autopublish is already running")
        return
    if "--once" in sys.argv:
        publish()
        return
    logging.info("Watching %s", make_pack.GAME)
    watch()


if __name__ == "__main__":
    main()
