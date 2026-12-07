"""Download the public mediclaim award compilations published by the Council for Insurance Ombudsmen.

Files land in data/raw/ombudsman/ (git-ignored). Files that the site no longer serves are skipped.
"""

from __future__ import annotations

import pathlib
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://cioins.co.in/GIC"
OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw" / "ombudsman"

SERIES = [
    ("mediclaim", "Mediclaim-Book{n}.pdf"),
    ("groupmediclaim", "GroupMediclaim-Book{n}.pdf"),
    ("mediclaim", "Individual Mediclaim - General{n}.pdf"),
    ("groupmediclaim", "Group Mediclaim- Gen{n}.pdf"),
]


def fetch(url: str, dest: pathlib.Path) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=120) as resp:
            data = resp.read()
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
        return False
    if not data.startswith(b"%PDF"):
        return False
    dest.write_bytes(data)
    return True


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    got = 0
    for folder, pattern in SERIES:
        for n in range(1, 46):
            name = pattern.format(n=n)
            dest = OUT / name.replace(" ", "_")
            if dest.exists() and dest.stat().st_size > 0:
                got += 1
                continue
            url = f"{BASE}/{folder}/{urllib.parse.quote(name)}"
            if fetch(url, dest):
                got += 1
                print(f"saved {dest.name}")
    print(f"{got} compilations in {OUT}")


if __name__ == "__main__":
    main()
