# Hardware release readiness matrix

**Current state (2026-12-11): native CAD exists and is ERC/DRC clean, but nothing is released for fabrication.** Both boards await second-engineer review; the modem board's module footprint is drawn from Quectel's hardware guide but not yet compared with Quectel's CAD file; no bench, radio or certification work has been done.

| Deliverable | State | What is needed to call it complete |
|---|---|---|
| Product architecture | Drafted | Review against deployment country and actual meter interface |
| Requirements: telemetry, AI, billing, tamper | Drafted | Confirm units, retention, forecast horizon, tariff/legal model |
| Controller (ESP32-S3-WROOM-1-N8) | Selected | Confirm memory and antenna keep-out on the built board |
| Cellular modem | Selected: Quectel EC200U-EU (LTE Cat 1) on a daughterboard | Confirm deployment country/operator, LTE bands, SIM/eSIM and certification route |
| Power architecture | Provisional | Confirm external DC range, battery autonomy and environmental range |
| Carrier schematic v0.2-rc1 | Native KiCad, ERC 0/0 (KiCad 9), netlist checked pin-by-pin | Second-engineer sign-off of the freeze |
| Carrier PCB v0.2 | Routed 4-layer, DRC 0 violations / 0 unconnected / schematic parity | Hand-tune USB pair, power-layout and DFM review, sign-off |
| Modem schematic + PCB v0.1 | Native KiCad, ERC pass, DRC 0/0; EC200U footprint drawn from HW Design V1.0 Fig. 2/39/40, board re-placed and re-routed ([FOOTPRINT_EC200U.md](kicad-modem/FOOTPRINT_EC200U.md)) | Compare the footprint with Quectel's CAD file or a module on a 1:1 print; review RF line against the real stack-up |
| 3D assembled and exploded views | Exported from the checked PCBs ([boards pages](visualization/boards/)) | Re-export after any layout change |
| BOM | Every fitted part has an MPN + LCSC code on both boards ([system BOM](BOM-system.md)) | Confirm VBAT TVS and SIM-holder size; check stock and lifecycle on the day; owner approval before any order |
| Gerbers and drill files | Review artefacts only (carrier) | Re-export after sign-off and inspect against the fabricator's rules |
| Pick-and-place / assembly drawing | Review artefacts only | Verify rotations/origins with the assembler's preview |
| Firmware | Builds and passes host tests in CI | Run on real boards on the bench |
| Server (API) | Per-device keys, PostgreSQL support, migrations, CI on PostgreSQL 16 | TLS, rate limiting, backups, key storage on the device, threat model |
| Electrical bench verification | Not run | Build isolated low-voltage test fixture and record results |
| Radio validation | Not run | Test actual modem/SIM/operator/bands and antenna in intended region |
| Product certification | Not done | Qualified review of metrology, gas safety, EMC, radio, cybersecurity and local law |

## Release rule

Do not label the design manufacturing-ready until native CAD exists, ERC/DRC results are reviewed, generated manufacturing files are inspected, and the prototype has passed its recorded bench tests. A green software workflow alone does not prove electrical safety, RF performance, metrology accuracy or regulatory compliance.

## Safe first prototype

- Synthetic pulse generator only.
- Isolated low-voltage power and input.
- No live gas installation, mains wiring, unknown sensor signals or valve-control outputs.
- No purchase or fabrication without explicit owner approval.

## What only the owner can do next (in order)

1. **Check the EC200U footprint against reality**: Quectel's own *Footprint & Part* file if it can be obtained
   (from a distributor or Quectel support), or a real module laid on a 1:1 print of the board. The footprint is drawn
   from the hardware guide ([how](kicad-modem/FOOTPRINT_EC200U.md)).
2. **Second-engineer review** of both schematics and both layouts, using the [system BOM](BOM-system.md), the DRC/ERC
   reports and the open items in [`kicad-modem/README.md`](kicad-modem/README.md).
3. **Approve an order** (boards + assembly + the off-board items in the system BOM). Nothing is ordered without it.
4. **Bench bring-up** on an isolated low-voltage bench with synthetic pulses only, following the
   [bring-up test plan](board-v0.1-bringup-test-plan.md); record every result.
5. **Radio test** with the chosen operator's SIM and antenna in the target region.
6. **Certification route** with qualified labs: metrology, gas safety, EMC, radio, cybersecurity, local law.
