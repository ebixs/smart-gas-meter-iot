<!--
  Smart Gas Meter IoT
  Languages: English | فارسی | Deutsch
-->

<div align="center">

# Smart Gas Meter IoT

### A modular, safety-conscious smart metering research prototype

**Embedded Systems · Custom PCB · Cellular IoT · Automated Billing · Data Analytics**

<p>
  <a href="#english"><img alt="English" src="https://img.shields.io/badge/Language-English-2457C5?style=flat-square"></a>
  <a href="#فارسی"><img alt="فارسی" src="https://img.shields.io/badge/زبان-فارسی-239B70?style=flat-square"></a>
  <a href="#deutsch"><img alt="Deutsch" src="https://img.shields.io/badge/Sprache-Deutsch-D5A100?style=flat-square"></a>
  <img alt="Status" src="https://img.shields.io/badge/Status-Early%20Stage-orange?style=flat-square">
  <img alt="Scope" src="https://img.shields.io/badge/Prototype-Lab%20Only-64748B?style=flat-square">
</p>

[Overview](#english) · [فارسی](#فارسی) · [Deutsch](#deutsch) · [Architecture](#architecture) · [Safety](#safety)

[Project site](https://ebixs.github.io/smart-gas-meter-iot/) · [Interactive Project Gallery](hardware/visualization/project-gallery.html) · [3D Concept View](hardware/visualization/smart-gas-meter-exploded.html) · [Visual Design Notes](hardware/visualization/README.md) · [Requirements](docs/requirements.md) · [Architecture Details](docs/architecture.md) · [Development API](docs/api-development.md) · [Production Architecture](docs/production-product-architecture.md) · [Design Decisions v1](hardware/design-decisions-v1.md) · [Release Readiness](hardware/release-readiness.md) · [Pinout & Test Points](hardware/pinout-and-testpoints-v0.2.md) · [AI, Billing & Tamper Requirements](docs/ai-billing-and-tamper-requirements.md) · [Telemetry Contract](docs/telemetry-contract.md) · [Telemetry JSON Schema](schemas/telemetry.schema.json) · [Board v0.1 Design](hardware/board-v0.1-design.md) · [Schematic Plan](hardware/board-v0.2-schematic-plan.md) · [Cellular Modem Interface](hardware/modem-daughterboard-interface.md) · [Board BOM](hardware/BOM-board-v0.1.md) · [Board Netlist Draft](hardware/board-v0.1-netlist-draft.csv) · [Native KiCad Schematic v0.2](hardware/kicad/smart_gas_meter_iot.kicad_sch) · [Schematic PDF](hardware/kicad/exports/smart_gas_meter_iot-schematic.pdf) · [CAD Reference Attribution](hardware/kicad/REFERENCE_ATTRIBUTION_AND_STATUS.md) · [v0.2 Netlist Draft](hardware/kicad/board-v0.2-netlist-draft.csv) · [v0.2 PCB Layout Plan](hardware/kicad/board-v0.2-layout-plan.md) · [PCB Layout Checklist](hardware/board-v0.1-layout-checklist.md) · [Bring-up Test Plan](hardware/board-v0.1-bringup-test-plan.md) · [Initial BOM](hardware/BOM-draft.md) · [Pulse Simulator Spec](hardware/pulse-simulator-spec.md) · [Software Simulator](simulator/pulse_simulator.py) · [Send Synthetic Data to API](simulator/push_to_api.py)

</div>

---

## Showcase

<p align="center">
  <a href="https://ebixs.github.io/smart-gas-meter-iot/"><img src="hardware/visualization/media/sgm-launch-film-poster.png" alt="Frame from the 30-second project film: the meter freezes its own reading at 00:00 on 1 Mehr 1405" width="820"></a>
  <br>
  <sub><a href="hardware/visualization/media/sgm-launch-film.mp4">30-second film (MP4)</a> · <a href="https://ebixs.github.io/smart-gas-meter-iot/">project site</a> · all data synthetic · bench prototype</sub>
</p>

| | What it is | Where |
|---|---|---|
| **Fleet console** | 240 simulated meters: readings, self-read invoices, forecasts, alerts | [`docs/dashboard`](docs/dashboard/index.html) · [live](https://ebixs.github.io/smart-gas-meter-iot/dashboard/) |
| **How a pulse works** | Interactive isometric figure: drums, reed pulser, cable, SGM display | [`hardware/visualization/anatomy`](hardware/visualization/anatomy/build.mjs) · [live](https://ebixs.github.io/smart-gas-meter-iot/anatomy/pulse-anatomy-light.html) |
| **Invoice check** | Scan an invoice's QR token, see what the issuer billed | [`docs/verify`](docs/verify/index.html) · [live](https://ebixs.github.io/smart-gas-meter-iot/verify/) |
| **Firmware** | ESP32-S3: debounced reed input, power-safe counter, Jalali self-reading, LTE + SMS fallback | [`firmware/`](firmware/README.md) |
| **Analytics & billing** | Fleet simulator, forecasts (WAPE 9.5 %), six fault detectors, bilingual PDF invoices | [`analytics/`](analytics/) · [report](docs/analytics/REPORT.md) |
| **Hardware** | KiCad 9 schematic, routed 4-layer PCB, BOM, v0.3 power/modem decisions | [`hardware/kicad`](hardware/kicad/) · [decisions](docs/hardware-decisions.md) · [system BOM](hardware/BOM-system.md) |
| **Modem board** | EC200U-EU daughterboard in KiCad: ERC/DRC clean, every fitted part has an MPN; module footprint drawn from Quectel's hardware guide and checked | [`hardware/kicad-modem`](hardware/kicad-modem/README.md) · [BOM](hardware/kicad-modem/exports/BOM-modem-v0.1.md) |
| **Exploded boards** | 3D exploded views of the carrier, the modem board and the block diagram, bilingual notes | [`hardware/visualization/boards`](hardware/visualization/boards/README.md) · [carrier](https://ebixs.github.io/smart-gas-meter-iot/boards/carrier.html) · [modem](https://ebixs.github.io/smart-gas-meter-iot/boards/modem.html) |
| **Schematic explorer** | Both schematics, net-by-net, with a block view and search | [`hardware/visualization/schematic`](hardware/visualization/schematic/README.md) · [live](https://ebixs.github.io/smart-gas-meter-iot/schematic/) |
| **Telemetry API** | FastAPI with a revocable key per meter, SQLite or PostgreSQL, versioned migrations | [`backend/`](backend/app.py) · [docs](docs/api-development.md) |
| **Film source** | Code-drawn 30 s film, deterministic frame capture | [`media/film`](media/film/BRIEF.md) |

> **Bench only.** The pulse input takes a synthetic 3.3 V signal; never connect a live gas meter, gas line, valve, mains or field wiring. An analytics alert is not proof of a leak. Invoice prices are illustrative.
>
> **فقط روی میز آزمایش.** ورودی پالس فقط سیگنال مصنوعی ۳٫۳ ولت می‌پذیرد؛ هرگز به کنتور، لوله گاز، شیر، برق شهر یا سیم‌کشی میدانی وصل نشود. هشدار تحلیلی اثبات نشت گاز نیست و قیمت‌های قبض نمونه‌اند.

---

<a id="english"></a>
## 🇬🇧 English

### Overview

**Smart Gas Meter IoT** is a proposed end-to-end prototype for exploring how embedded electronics, simulated meter pulses, cellular connectivity, and a Python backend can work together to monitor consumption and prepare billing records.

The project is being developed as a practical engineering portfolio: from circuit and PCB design to firmware, data services, a dashboard, and analytics. **Built so far:** KiCad schematic and routed PCB, ESP32-S3 bench firmware, telemetry contract v2 with a batch API, the analytics and billing pipeline, a fleet console and an invoice verification page (see Showcase). **Not done:** a fabricated and flashed board, field trials, any certification. Anything not listed as built is still a plan.

### Current engineering baseline

- ESP32-S3-WROOM-1-N8 is a candidate controller, not a frozen component choice.
- Cellular communication is planned through a separate modem interface so the modem can be selected after checking the target region, operator, bands and certification path.
- The board direction is a larger, test-friendly four-layer design, subject to electrical and layout review.
- Early tests must use synthetic pulses and isolated low-voltage circuits only.
- AI anomaly flags are advisory and cannot establish that a gas leak exists.
- Billing output remains a prototype report until metrology and legal requirements are established.

### Planned capabilities

- Embedded controller, local storage, timekeeping and status indicators.
- Safe pulse simulation without connecting to a live gas meter.
- Cellular telemetry with local queueing and retry after reconnect.
- Python API, database, device records and validation.
- Traceable draft invoices with tariff versioning and QR verification.
- Consumption trends, forecasts, anomaly flags, tamper/fault events and device-health monitoring.
- Engineering documentation, native schematic, PCB layout, 3D assembly views and test plans.

### Development roadmap

- [x] Draft initial requirements and system interfaces.
- [x] Specify simulator acceptance tests and add a software telemetry fixture.
- [x] Add unit tests for the simulator and GitHub Actions CI workflow.
- [x] Define the versioned telemetry contract and JSON Schema.
- [x] Document the initial controller/board concept, cellular interface, product architecture, pinout proposal and release gates.
- [x] Add a standalone interactive isometric concept illustration (not CAD-derived or fabrication-ready).
- [x] Rebuild the native KiCad schematic from a reviewed design table (v0.2): KiCad 9 ERC 0 errors / 0 warnings, exported netlist checked pin-by-pin against the design.
- [x] Select exact, orderable parts (MPN + LCSC) checked against datasheets; schematic freeze candidate v0.2-rc1 ([part selection](hardware/kicad/PART_SELECTION.md)).
- [ ] Second-engineer sign-off of the schematic freeze.
- [x] Create a routed 4-layer KiCad PCB from the schematic: KiCad 9 DRC 0 violations / 0 unconnected / 0 schematic-parity issues, with CAD-derived 3D renders ([PCB design](hardware/kicad/PCB_DESIGN.md)).
- [ ] Hand-tune the USB pair, review the power layout and DFM, and get second-engineer sign-off before ordering boards.
- [x] Complete BOM with exact parts and alternates for both boards ([system BOM](hardware/BOM-system.md)); still to confirm: modem VBAT TVS and SIM-holder size.
- [x] Run electrical-rule and design-rule checks (ERC and DRC clean; reports in `hardware/kicad/exports/`).
- [x] Export Gerbers, drill, BOM and pick-and-place files as **review artefacts** (not released for fabrication).
- [x] Add a development-only FastAPI + SQLite ingestion API with duplicate-safe records, bearer-token protection, pulse-delta reporting and a local dashboard (`/dashboard`).
- [x] Add firmware (host-tested in CI), fleet analytics and draft billing ([`firmware/`](firmware/README.md), [`analytics/`](analytics/)).
- [x] Add per-device keys (issue, rotate, revoke; a key can only upload its own meter's readings) and a PostgreSQL path with versioned migrations, tested in CI ([API docs](docs/api-development.md)).
- [x] Design the EC200U-EU modem daughterboard in KiCad (ERC/DRC clean) with exploded 3D pages and a schematic explorer.
- [x] Replace the modem's placeholder EC200U footprint with one drawn from Quectel's hardware guide (pin map cross-checked), then re-place and re-route ([how](hardware/kicad-modem/FOOTPRINT_EC200U.md)).
- [ ] Compare the EC200U footprint with Quectel's own CAD file or a real module on a 1:1 print.
- [ ] Production server hardening: TLS, rate limits, backups, protected key storage on the device.
- [ ] Run recorded low-voltage bench tests and later region-specific radio validation.
- [ ] Complete qualified safety, metrology, EMC, radio, cybersecurity and regulatory reviews.

---

<a id="فارسی"></a>
## 🇮🇷 فارسی

<div dir="rtl" align="right">

### معرفی پروژه

**کنتور گاز هوشمند اینترنت اشیا (Smart Gas Meter IoT)** پروژه‌ای برای ارتقای یک ایده سخت‌افزاری قدیمی با رویکرد مهندسی جدید است؛ از طراحی برد و ارتباط سلولی تا ثبت داده، تحلیل مصرف و تولید گزارش صورتحساب.

### تصمیم‌های طراحی فعلی

- میکروکنترلر ESP32-S3-WROOM-1-N8 گزینه اولیه است و تا بررسی مدار نهایی، قطعه قطعی محسوب نمی‌شود.
- مودم سیم‌کارتی به‌صورت ماژول جداشدنی طراحی می‌شود تا انتخاب مدل به پوشش شبکه، اپراتور، باندها و تأییدیه‌ها وابسته بماند.
- جهت طراحی برد، نمونه‌ای بزرگ‌تر و چهارلایه با نقاط تست فراوان است؛ تعداد لایه‌ها و ابعاد پس از طراحی و بررسی نهایی می‌شود.
- آزمون اولیه فقط با پالس مصنوعی و مدار کم‌ولتاژ ایزوله انجام می‌شود.
- تحلیل ناهنجاری مصرف به‌تنهایی اثبات‌کننده نشت گاز نیست.
- صورتحساب تا تعیین الزامات قانونی و اندازه‌گیری، گزارش آزمایشی است.

### وضعیت واقعی پروژه

مستندات معماری، نیازمندی‌ها، رابط مودم، نگاشت اولیه پایه‌ها و برنامه آمادگی ساخت در مخزن قرار گرفته‌اند. شماتیک بومی KiCad نسخه v0.2 به‌صورت کنترل‌شده از نو ساخته شده و ERC آن بدون خطاست. PCB چهارلایه هم از روی همین شماتیک مسیرکشی شده و DRC آن بدون خطا و کاملاً منطبق با شماتیک است. با این حال **فایل‌های ساخت فقط برای بازبینی هستند** و پیش از سفارش، مسیر USB، چیدمان تغذیه و بررسی مهندس دوم باید تکمیل شود؛ برد مودم EC200U-EU هم در KiCad طراحی شده و فوت‌پرینت ماژول آن اکنون از روی راهنمای سخت‌افزار Quectel ساخته و بررسی شده است (هنوز با فایل CAD خود Quectel مقایسه نشده). سرور اکنون برای هر کنتور کلید جدا دارد و با PostgreSQL هم کار می‌کند. بنابراین پروژه هنوز آماده سفارش PCB یا مونتاژ نیست.

### نقشه راه

- [x] تدوین نیازمندی‌ها، معماری و قرارداد داده.
- [x] ساخت شبیه‌ساز نرم‌افزاری، ابزار ارسال داده مصنوعی به API و آزمون‌های خودکار.
- [x] مستندسازی تصمیم‌های اولیه برد، رابط مودم، نقاط تست و معیارهای آماده‌سازی ساخت.
- [x] افزودن API آزمایشی FastAPI و SQLite با توکن دسترسی، جلوگیری از تکرار، گزارش اختلاف شمارنده پالس و داشبورد محلی (`/dashboard`).
- [x] کلید مستقل برای هر کنتور (صدور، تعویض، ابطال؛ هر کلید فقط داده‌ی کنتور خودش را می‌فرستد) و پشتیبانی PostgreSQL با مهاجرت نسخه‌دار، آزموده در CI.
- [x] فریم‌ور (آزموده روی میزبان در CI)، تحلیل ناوگان و صورتحساب آزمایشی.
- [ ] سخت‌سازی سرور برای بهره‌برداری: TLS، محدودیت نرخ، پشتیبان‌گیری و نگهداری امن کلید روی دستگاه.
- [x] بازسازی شماتیک بومی KiCad از جدول طراحی (v0.2): ERC در KiCad 9 بدون خطا و هشدار، و تطبیق پایه‌به‌پایه نت‌لیست با طراحی.
- [x] انتخاب قطعات دقیق و قابل سفارش (MPN و کد LCSC) با بررسی دیتاشیت؛ نسخه‌ی کاندید فریز شماتیک v0.2-rc1.
- [ ] تأیید نهایی فریز شماتیک توسط یک مهندس دوم.
- [x] طراحی و مسیرکشی PCB چهارلایه و بررسی DRC (بدون خطا، بدون اتصال باز و منطبق با شماتیک).
- [x] استخراج نمای سه‌بعدی از مدل واقعی PCB.
- [x] تکمیل BOM هر دو برد با MPN، کد LCSC و قطعات جایگزین؛ دو مورد باقی‌مانده: TVS ورودی VBAT مودم و اندازه‌ی جای سیم‌کارت.
- [x] طراحی برد مودم EC200U-EU در KiCad (ERC و DRC بدون خطا) با نمای سه‌بعدی انفجاری و مرورگر شماتیک.
- [x] ساخت فوت‌پرینت EC200U از روی راهنمای سخت‌افزار Quectel (با بررسی نقشه‌ی پایه‌ها) و چیدمان و مسیرکشی دوباره‌ی برد مودم.
- [ ] مقایسه‌ی فوت‌پرینت با فایل CAD خود Quectel یا با یک ماژول واقعی روی چاپ ۱:۱.
- [x] تولید Gerber، فایل سوراخ‌کاری و فایل‌های مونتاژ برای بازبینی (هنوز برای سفارش ساخت تأیید نشده).
- [ ] اجرای آزمون‌های ثبت‌شده با مدار کم‌ولتاژ.
- [ ] ارزیابی تخصصی ایمنی، اندازه‌گیری، رادیویی، EMC و مقررات پیش از استفاده عملیاتی.

</div>

---

<a id="deutsch"></a>
## 🇩🇪 Deutsch

Smart Gas Meter IoT is a modular engineering prototype for simulated pulse acquisition, cellular telemetry, data analysis and draft billing. The repository documents the intended design and separates documented proposals from implemented and verified hardware.

The current baseline proposes an ESP32-S3 controller, a modular cellular interface and a larger test-friendly PCB. A FastAPI service (SQLite or PostgreSQL) and local dashboard accept/view synthetic telemetry, give each meter its own revocable key that can only upload that meter's readings, keep reads behind an operator token, and reject conflicting duplicate sequences. It is not yet production-secure (no TLS, rate limiting or protected key storage on the device). An EC200U-EU modem daughterboard is drawn in KiCad and passes ERC/DRC, and its module footprint is now drawn from Quectel's hardware design guide. A rebuilt native KiCad schematic (freeze candidate v0.2-rc1, exact parts selected) passes KiCad 9 ERC with no violations, but awaits second-engineer sign-off; a routed 4-layer PCB passes DRC with schematic parity and has CAD-derived 3D renders; Gerbers exist as review artefacts only, pending USB-pair tuning, power-layout/DFM review and sign-off. Only isolated low-voltage laboratory tests using synthetic pulses are in scope at this stage.

---

<a id="architecture"></a>
## System architecture / معماری سیستم

```mermaid
flowchart LR
    A["Pulse Simulator"] --> B["Embedded Controller"]
    B --> C["Local Storage"]
    B --> D["Cellular IoT"]
    D --> E["Python API"]
    E --> F[("Database")]
    F --> G["Billing Service"]
    F --> H["Dashboard & Analytics"]
```

This is the planned architecture, not a claim that all components have been implemented.

<a id="safety"></a>
## Safety and scope / ایمنی

- Laboratory prototype only. Use simulated pulses and low-voltage test circuits.
- Do not connect this prototype to a live gas line, operational meter, mains wiring or unknown field signals.
- This project is not a certified measuring instrument, leak detector, billing authority or safety device.
- Real deployment requires qualified review and applicable metrology, gas-safety, radio, EMC, cybersecurity and local regulatory compliance.
- No component ordering or fabrication is authorized without explicit owner approval.

## Project history / سابقه پروژه

In 1396 SH (2017–2018), the project owner personally designed and built an original smart gas meter prototype for Iran Gas Company in Shahrekord, Chaharmahal and Bakhtiari Province, Iran. This repository documents a modernized development effort; historical work must not be confused with new features that remain unimplemented or untested.

## License

**All rights reserved.** © 2026 Ebrahim Salimi Bani (ebixs). No license is granted: copying, modifying, distributing, manufacturing or otherwise using any part of this repository needs prior written permission. Viewing and forking on GitHub are allowed only as GitHub's Terms of Service provide. See [`LICENSE`](LICENSE).

**همهٔ حقوق محفوظ است.** © ۱۴۰۵ ابراهیم سلیمی بنی (ebixs). هرگونه کپی، تغییر، توزیع، ساخت یا استفاده از این مخزن بدون اجازهٔ کتبی مجاز نیست. متن کامل در [`LICENSE`](LICENSE).


### v0.2 hardware design drafts
- [PCB design & 3D renders](hardware/kicad/PCB_DESIGN.md) · [DRC report](hardware/kicad/exports/pcb/drc-kicad-9.rpt) · [Gerbers (review only)](hardware/kicad/exports/pcb/gerbers/)
- [Native schematic v0.2-rc1 (PDF)](hardware/kicad/exports/smart_gas_meter_iot-schematic.pdf) · [KiCad ERC report](hardware/kicad/exports/erc-kicad-9.0.3.rpt) · [BOM](hardware/kicad/exports/BOM-v0.2-rc1.md) · [JLCPCB BOM (CSV)](hardware/kicad/exports/BOM-v0.2-rc1-jlcpcb.csv) · [Part selection](hardware/kicad/PART_SELECTION.md)
- [Design table — single source of truth](hardware/kicad/design_v02.py) and [how the schematic is generated and verified](hardware/kicad/README.md)
- [Candidate pin-to-net map (CSV)](hardware/kicad/board-v0.2-netlist-draft.csv)
- [PCB placement and routing plan](hardware/kicad/board-v0.2-layout-plan.md)
- [Native KiCad delivery gate](hardware/kicad/NATIVE_CAD_DELIVERY_GATE.md)

Schematic (ERC-clean) and routed PCB (DRC-clean, schematic parity) exist for review. Fabrication still waits on USB-pair tuning, power-layout/DFM review, land-pattern checks and sign-off.
