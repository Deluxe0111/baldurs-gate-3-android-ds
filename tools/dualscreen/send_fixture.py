"""Send clearly labelled synthetic snapshots to an Android companion over adb.
Run while Preview state bridge is open. Ctrl+C stops sending.
"""
import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path

DEFAULT = "/sdcard/Android/data/ch.plum.bg3/files/user/Larian Studios/Baldur's Gate 3/Script Extender/ThorCompanion"

def adb(*args):
    return subprocess.check_output(["adb", *args], text=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", default=DEFAULT)
    args = p.parse_args()
    if not args.directory.startswith("/") or "\n" in args.directory:
        p.error("Expected absolute Android directory")
    import shlex
    remote = args.directory.rstrip("/")
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "state.json"
        sequence = 0
        session = None
        while True:
            req = json.loads(adb("shell", "cat " + shlex.quote(remote + "/request.json")))
            if req.get("schema_version") != 1 or not isinstance(req.get("session"), str):
                raise ValueError("Invalid bridge request")
            if session != req["session"]:
                session, sequence = req["session"], 0
            sequence += 1
            data = {
                "schema_version": 1, "source": "fixture", "session": session, "sequence": sequence,
                "character": {"id": "fixture", "name": "Test Wizard", "hp": 18 + sequence % 7, "max_hp": 24},
                "spells": [{"id": "Projectile_FireBolt", "name": "Fire Bolt"},
                           {"id": "Projectile_RayOfFrost", "name": "Ray of Frost"},
                           {"id": "Projectile_MagicMissile", "name": "Magic Missile"}],
                "resources": [{"id": "fixture-spell-slot", "name": "Spell slot", "level": 1, "amount": 2, "max": 3}],
                "inventory": [{"id": "fixture-item", "name": "Test potion"}],
            }
            local.write_text(json.dumps(data), encoding="utf-8")
            adb("push", str(local), remote + "/state.tmp")
            adb("shell", "mv " + shlex.quote(remote + "/state.tmp") + " " + shlex.quote(remote + "/state.json"))
            print(f"Fixture snapshot {sequence}", flush=True)
            time.sleep(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
