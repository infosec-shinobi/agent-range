"""Refresh the Build snapshot in ROADMAP.md from its work-package tables."""
import argparse
from collections import Counter
from pathlib import Path
import re

ROADMAP = Path(__file__).resolve().parents[1] / "ROADMAP.md"
START = "<!-- roadmap-snapshot:start -->"
END = "<!-- roadmap-snapshot:end -->"
SYMBOLS = {
    "Complete": "🟩",
    "In progress": "🟦",
    "Awaiting validation": "🟨",
    "Blocked": "🟥",
    "Open": "⬜",
}


def render_snapshot(roadmap: str) -> str:
    _, section = roadmap.split("\n## Work packages\n", 1)
    section = section.split("\n## ", 1)[0]
    tracks: dict[str, list[str]] = {}
    seen: set[str] = set()
    title = ""
    for line in section.splitlines():
        if line.startswith("### "):
            title = line.removeprefix("### ")
            if not re.fullmatch(r"[A-Z] — .+", title) or title in tracks:
                raise ValueError(f"Invalid track heading {title!r}")
            tracks[title] = []
        if not line.startswith("|"):
            continue
        columns = line.split("|", 3)
        if len(columns) != 4:
            raise ValueError(f"Expected separate ID and Status columns in {line!r}")
        package, status = (cell.strip() for cell in columns[1:3])
        if (package, status) in (("ID", "Status"), ("---", "---")):
            continue
        if not title or status not in SYMBOLS or not re.fullmatch(r"[A-Z][0-9]{2,}", package):
            raise ValueError(f"Invalid work-package ID or status in {line!r}")
        if package[0] != title[0] or package in seen:
            raise ValueError(f"Duplicate or misplaced package {package}")
        seen.add(package)
        tracks[title].append(status)
    if not tracks or any(not packages for packages in tracks.values()):
        raise ValueError("Each roadmap track must have work packages")

    totals = Counter(status for packages in tracks.values() for status in packages)
    total = totals.total()
    complete = totals["Complete"]
    rows = [
        f"**{complete} of {total} work packages complete ({complete / total:.0%}).**",
        "",
        "| Track | Complete | Work packages |",
        "| --- | ---: | --- |",
    ]
    for title, packages in tracks.items():
        anchor = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        squares = " ".join(SYMBOLS[status] for status in packages)
        rows.append(f"| [{title}](#{anchor}) | {packages.count('Complete')}/{len(packages)} | {squares} |")
    rows.extend(("", " · ".join(f"{symbol} {status}" for status, symbol in SYMBOLS.items())))
    return "\n".join(rows)


def refresh(roadmap: str) -> str:
    if roadmap.count(START) != 1 or roadmap.count(END) != 1:
        raise ValueError("Expected one pair of roadmap snapshot markers")
    before, block = roadmap.split(START, 1)
    _, after = block.split(END, 1)
    return f"{before}{START}\n{render_snapshot(roadmap)}\n{END}{after}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the snapshot needs to be regenerated.")
    options = parser.parse_args()
    try:
        with ROADMAP.open(encoding="utf-8", newline="") as file:
            original = file.read()
        newline = "\r\n" if "\r\n" in original else "\n"
        updated = refresh(original.replace("\r\n", "\n")).replace("\n", newline)
        if original == updated:
            print("Roadmap snapshot is current.")
            return 0
        if options.check:
            print("Roadmap snapshot is stale. Run python tools/update_roadmap_snapshot.py.")
            return 1
        with ROADMAP.open("w", encoding="utf-8", newline="") as file:
            file.write(updated)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Roadmap snapshot error: {error}\n")
    print("Updated the roadmap snapshot.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
