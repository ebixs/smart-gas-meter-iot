"""Write the modem daughterboard BOM (Markdown + JLCPCB CSV) from design_modem_v01.PARTS.

Refs, values and footprints come from the design table, so the BOM cannot drift from the
schematic; this file only adds the selected manufacturer part for each value. Part numbers
and LCSC codes were checked against the JLCPCB/LCSC library on 2026-12-11; stock and price
change daily. `python3 hardware/kicad-modem/tools/make_bom.py --check` fails if the
committed files are stale or a fitted part has no selection.
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from design_modem_v01 import PARTS  # noqa: E402

OUT_MD = HERE / "exports" / "BOM-modem-v0.1.md"
OUT_CSV = HERE / "exports" / "BOM-modem-v0.1-jlcpcb.csv"

# (value as in the design, footprint) -> (manufacturer, MPN, LCSC, note)
SELECTION: dict[tuple[str, str], tuple[str, str, str, str]] = {
    ("EC200U-EU (LTE Cat 1)", "Quectel_EC200U_LCC-LGA-144"):
        ("Quectel", "EC200U-EU (ordering code per Quectel)", "C3515911",
         "LCC+LGA-144, 31 x 28 mm. Footprint drawn from HW Design V1.0 (FOOTPRINT_EC200U.md); usually bought from a Quectel distributor."),
    ("100uF 6.3V Ta", "CP_EIA-3528-21_Kemet-B"):
        ("KEMET", "T520B107M006ATE040", "C116740", "Polymer tantalum, 40 mOhm ESR; 6.3 V on a <=4.3 V rail."),
    ("100nF", "C_0402_1005Metric"): ("Murata", "GRM155R71C104KA88D", "C71629", "X7R 16 V"),
    ("33pF", "C_0402_1005Metric"): ("Samsung", "CL05C330JB5NNNC", "C70465", "C0G 50 V"),
    ("10pF", "C_0402_1005Metric"): ("Murata", "GRM1555C1H100JA01D", "C76946", "C0G 50 V"),
    ("2.2uF", "C_0402_1005Metric"): ("Murata", "GRM155R61A225KE95D", "C77002", "X5R 10 V"),
    ("10nF", "C_0402_1005Metric"): ("Murata", "GRM155R71H103KA88D", "C77019", "X7R 50 V"),
    ("TVS 4.7V standoff (to select)", "D_SMB"):
        ("RUILON", "SMBJ5.0A", "C10204",
         "Candidate: VRWM 5.0 V, VBR 6.4 V min, clamp 9.2 V @ 65 A, leakage up to 800 uA @ 5 V. "
         "Quectel's reference design (V1.1, D0302) uses Wayon WS4.5D3HV (SOD-323F, VRWM 4.7 V, LCSC C5196952, no JLCPCB stock on 2026-12-14); switching to it needs a SOD-323 footprint."),
    ("4.7k", "R_0402_1005Metric"): ("YAGEO", "RC0402FR-074K7L", "C105871", "1 %"),
    ("47k", "R_0402_1005Metric"): ("YAGEO", "RC0402FR-0747KL", "C93943", "1 %"),
    ("10k", "R_0402_1005Metric"): ("YAGEO", "RC0402FR-0710KL", "C60490", "1 %"),
    ("1k", "R_0402_1005Metric"): ("YAGEO", "RC0402FR-071KL", "C106235", "1 %"),
    ("0R", "R_0402_1005Metric"): ("YAGEO", "RC0402JR-070RL", "C60485", "jumper"),
    ("MMBT3904", "SOT-23"): ("onsemi", "MMBT3904LT1G", "C81464", ""),
    ("DMG2302U", "SOT-23"): ("Diodes Inc.", "DMG2302U-7", "C96613", "VGS(th) <= 1.0 V, works from a 1.8 V gate"),
    ("Green LED", "LED_0603_1608Metric"):
        ("Everlight", "19-217/G7C-AN1P2/6T", "C2986030",
         "Yellow-green, VF ~2.0 V: about 1.7 mA from 3.8 V through R10 (a 3.3 V emerald-green LED would barely light)."),
    ("ESD224DQAR", "USON-10_2.5x1.0mm_P0.5mm"): ("Texas Instruments", "ESD224DQAR", "C1981316", "0.5 pF/line"),
    ("micro-SIM holder", "microSIM_JAE_SF53S006VCBR2000"):
        ("JAE", "SF53S006VCBR2000", "C2929301",
         "Digi-Key/Octopart list it as micro-SIM (the design's 3FF); JLCPCB's listing says nano-SIM - "
         "confirm the card size and ejector type on JAE's drawing before layout review."),
    ("u.FL antenna (LTE main)", "U.FL_Hirose_U.FL-R-SMT-1_Vertical"):
        ("Hirose", "U.FL-R-SMT-1(10)", "C88373", "Antenna and pigtail are off-board items (see system BOM)."),
}
ALTERNATES = {
    "T520B107M006ATE040": "KEMET T520B107M006ATE045 (C2158202)",
    "SMBJ5.0A": "Littelfuse SMBJ5.0A or any SMB 5.0 V unidirectional TVS with the same ratings",
    "DMG2302U-7": "Diodes DMG2302UK-7 (C460977)",
    "MMBT3904LT1G": "LRC LMBT3904LT1G (C49580)",
    "19-217/G7C-AN1P2/6T": "Everlight 19-217/G7C-AM1N2B/6T (C2987554)",
    "ESD224DQAR": "TI ESD204DQAR (C553132) - same package, check capacitance",
    "CL05C330JB5NNNC": "Murata GRM1555C1H330JA01D (C76964)",
}
NOT_FITTED_VALUES = {"NM"}


def rows():
    groups: "OrderedDict[tuple, list]" = OrderedDict()
    for p in PARTS:
        if p.ref.startswith("TP"):
            continue
        base_value = p.value.replace(" (DNP)", "")
        key = (base_value, p.footprint, p.dnp or base_value in NOT_FITTED_VALUES, p.mpn == "generic")
        groups.setdefault(key, []).append(p.ref)
    out = []
    for (value, fp, dnp, generic), refs in groups.items():
        refs.sort(key=lambda r: (r.rstrip("0123456789"), int("".join(c for c in r if c.isdigit()) or 0)))
        if generic:
            sel = ("-", "generic", "-", "hand-fit / bench part")
            fit = "DNP" if dnp else "hand-fit"
        elif value in NOT_FITTED_VALUES:
            sel = ("-", "-", "-", "pi-network shunt footprint, fitted only when tuning the antenna")
            fit = "DNP"
        else:
            sel = SELECTION.get((value, fp))
            if sel is None:
                raise SystemExit(f"no part selected for {refs} value={value!r} footprint={fp!r}")
            fit = "DNP" if dnp else "SMT"
        out.append((len(refs), refs, value, fp, fit, *sel))
    return out


def render_md(data) -> str:
    lines = [
        "# BOM - modem daughterboard v0.1 (generated by `tools/make_bom.py` from `design_modem_v01.py`)",
        "",
        "Part numbers and LCSC codes were checked against the JLCPCB/LCSC library on 2026-12-11. Stock and prices",
        "change daily. **Not approved for purchase**: the EC200U footprint is drawn from the guide, not Quectel's CAD file, and the board has not had",
        "its second-engineer review. Test points TP1-TP8 are bare pads and are not listed.",
        "",
        "| Qty | Refs | Value | Manufacturer | MPN | LCSC | Footprint | Fit | Note |",
        "|---:|---|---|---|---|---|---|---|---|",
    ]
    for qty, refs, value, fp, fit, mfr, mpn, lcsc, note in data:
        lines.append(f"| {qty} | {', '.join(refs)} | {value} | {mfr} | {mpn} | {lcsc} | `{fp}` | {fit} | {note} |")
    lines += ["", "## Alternates", "", "| Primary | Alternate |", "|---|---|"]
    lines += [f"| {a} | {b} |" for a, b in ALTERNATES.items()]
    lines += [
        "",
        "## Open items before freeze",
        "",
        "- Compare the EC200U footprint with Quectel's file (`tools/compare_ec200u_footprint.py`) or a 1:1 print.",
        "- VBAT TVS: decide between the SMBJ5.0A candidate and Quectel's reference part WS4.5D3HV (SOD-323F).",
        "- Quectel's reference design (note 7) recommends a TVS on VDD_EXT; this board has none yet.",
        "- Confirm the SIM holder's card size and ejector type on JAE's drawing (distributor listings disagree).",
        "- Check the J1 socket's per-pin current rating for 2 A modem bursts, or feed the module through J2.",
        "",
    ]
    return "\n".join(lines)


def render_csv(data) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for qty, refs, value, fp, fit, mfr, mpn, lcsc, note in data:
        if fit == "SMT" and lcsc != "-":
            w.writerow([value, ",".join(refs), fp, lcsc])
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if the committed BOM files are stale")
    args = ap.parse_args()
    data = rows()
    md, csv_text = render_md(data), render_csv(data)
    if args.check:
        stale = [p.name for p, t in ((OUT_MD, md), (OUT_CSV, csv_text)) if not p.exists() or p.read_text() != t]
        if stale:
            print("stale:", ", ".join(stale))
            return 1
        print(f"BOM up to date: {len(data)} lines")
        return 0
    OUT_MD.write_text(md)
    OUT_CSV.write_text(csv_text)
    print(f"wrote {OUT_MD.name} and {OUT_CSV.name} ({len(data)} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
