import os
from pathlib import Path
import subprocess
import sys

import sikarugir
from zero_sievert import GAME_DIR, PLUS, plain, read_selection


def install_queue(app):
    queue = plain(app / sikarugir.PROFILE / "discover_queue.json")
    ids = read_selection(queue) if queue.is_file() else set()
    if not ids:
        print("No pending installs. Use Install in Mods → Discover.")
        return
    if PLUS in ids:
        raise ValueError("ZS+ is already required for Discover. Use Install in Discover for the other items.")
    print("Workshop IDs:", ", ".join(sorted(ids)))
    print("Quit ZERO Sievert first. Only install mods you trust.")
    if input("Install these mods? [y/N] ").strip().lower() != "y":
        print("Queue unchanged.")
        return
    command = [GAME_DIR / "install.sh", "--sikarugir", "--mods-only", "--download"]
    for item in sorted(ids):
        command.extend(["--mod", item])
    subprocess.run(command, check=True, env=dict(os.environ, SIKARUGIR_APP=str(app), STEAM_USER=""))
    if read_selection(plain(queue)) == ids:
        queue.unlink()
    print("Open ZERO Sievert and enable the new mods in Mods → Installed.")


if __name__ == "__main__":
    try:
        wrapper = Path(os.environ.get("SIKARUGIR_APP", Path.home() / "Applications/Sikarugir" / sikarugir.NAME))
        install_queue(wrapper)
    except (OSError, ValueError, subprocess.CalledProcessError, EOFError) as error:
        sys.exit(f"Queued install stopped. Queue retained. {error}")
