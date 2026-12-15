#!/usr/bin/env python3
"""Compare our EC200U footprint (generate_schematic.ec200u_pads) with another EC200U footprint.

Use it when Quectel's own "EC200U Series Footprint & Part" file (converted to KiCad) or any
third-party footprint turns up:

    python3 hardware/kicad-modem/tools/compare_ec200u_footprint.py OTHER.kicad_mod
    python3 hardware/kicad-modem/tools/compare_ec200u_footprint.py BOARD.kicad_pcb --footprint EC200U

Pads are matched by number. Positions are compared in the footprint's own frame (KiCad, top
view, y down); a .kicad_pcb footprint's own placement is ignored. Exit code 1 if any pad is
missing, extra, moved by more than --tol mm or has a different size.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_schematic import ec200u_pads  # noqa: E402


def block(text: str, start: int) -> str:
    depth = 0
    for i in range(start, len(text)):
        depth += text[i] == "("
        depth -= text[i] == ")"
        if depth == 0:
            return text[start:i + 1]
    raise SystemExit("unbalanced S-expression")


def other_pads(path: Path, name_hint: str) -> dict[int, tuple[float, float, float, float]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix == ".kicad_pcb":
        m = re.search(r'\(footprint "([^"]*' + re.escape(name_hint) + r'[^"]*)"', text, re.I)
        if not m:
            raise SystemExit(f"no footprint matching {name_hint!r} in {path}")
        text = block(text, m.start())
    pads = {}
    pad_re = r'\(pad "(\d+)" smd \w+\s*\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)\s*\(size ([\d.]+) ([\d.]+)\)'
    for m in re.finditer(pad_re, text):
        n, x, y, rot, sx, sy = m.groups()
        sx, sy = float(sx), float(sy)
        if rot and round(float(rot)) % 180 == 90:
            sx, sy = sy, sx
        pads[int(n)] = (float(x), float(y), sx, sy)
    return pads


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("other", type=Path)
    ap.add_argument("--footprint", default="EC200U", help="name fragment when OTHER is a .kicad_pcb")
    ap.add_argument("--tol", type=float, default=0.02, help="position tolerance in mm")
    args = ap.parse_args()
    ours = ec200u_pads()
    theirs = other_pads(args.other, args.footprint)
    problems = 0
    for n in sorted(set(ours) | set(theirs)):
        if n not in theirs:
            print(f"pad {n}: missing in other"); problems += 1; continue
        if n not in ours:
            print(f"pad {n}: extra in other"); problems += 1; continue
        _, x, y, sx, sy = ours[n]
        ox, oy, osx, osy = theirs[n]
        notes = []
        if abs(x - ox) > args.tol or abs(y - oy) > args.tol:
            notes.append(f"position ours ({x:.3f}, {y:.3f}) other ({ox:.3f}, {oy:.3f}) "
                         f"d=({ox - x:+.3f}, {oy - y:+.3f})")
        if abs(sx - osx) > args.tol or abs(sy - osy) > args.tol:
            notes.append(f"size ours {sx}x{sy} other {osx}x{osy}")
        if notes:
            print(f"pad {n}: " + "; ".join(notes)); problems += 1
    print(f"{len(theirs)} pads in other, {len(ours)} in ours, {problems} differences")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
