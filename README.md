# HUB 4x4 Quality Dashboard (Ignition Perspective)

Ignition 8.1 project with a Perspective version of the HUB 4x4 quality dashboard.

## Contents

| Path | What |
|---|---|
| `com.inductiveautomation.perspective/views/HUB4x4/QualityDashboard` | Main dashboard (page `/`) |
| `.../views/HUB4x4/Components/*` | Reusable views: KpiTile, BarRow, LineStatusRow, AbnormalItem |
| `.../views/HUB4x4/Popups/AbnormalDetail` | "More detail" popup |
| `ignition/script-python/hub4x4/data` | Data provider (`hub4x4.data.getDashboard`) |
| `db/hub4x4_schema.sql` | Tables used when reading from a database |
| `assets/layout/` | Line layout picture and per-point highlight overlays (embedded into the view) |
| `tools/make_layout_assets.py` | Rebuilds the overlays from `line_layout_source.png` (needs Pillow, numpy, scipy) |
| `tools/build_views.py` | Generator for the view JSON. Edit layout here, then run `python3 tools/build_views.py` |

## Dashboard sections

- KPI: Total Plan, FG, OK, NG, PPM, Repair status (Total / Closed / On Process)
- Period buttons Hourly / Daily / Weekly / Monthly + date range (from / to)
- Inspection Item Point A-F: click to switch the control chart (UCL / LCL / Target, warning points in orange)
- Line Layout: picture of the line; the stations of the selected Inspection Item are highlighted
  (A: 110A/110B, B: 120A/120B, C: 130A/130B/130C, D: 140A/140B/140C, E: 125A/125B, F: Q)
- Production Line: performance % with green (>=97) / orange (>=90) / red dot
- Total NG tendency, OP Performance, Top 5 Defects, Repair cause
- Abnormal List (NG + Repair) with a "More detail" popup

Data refreshes every 10 seconds (`now(10000)` in the `view.custom.data` binding).

## Install

1. Copy this folder to `<Ignition>/data/projects/<ProjectName>/` (or zip it and use Gateway → Projects → Import).
2. Gateway scans projects automatically; or open the project in the Designer.
3. Open `http://<gateway>:8088/data/perspective/client/<ProjectName>/`.

## Simulated data → real database

The dashboard runs on simulated data by default. To use a database:

1. Create the tables in `db/hub4x4_schema.sql` and feed them from your PLC/MES (Transaction Groups, gateway scripts, etc.).
2. In `hub4x4/data` set `USE_DB = True` and `DB = "<your DB connection name>"`.

Control-chart limits per point live in `LIMITS` in the same script (the DB version reads them from `hub_inspection`).
PPM is calculated as `NG / FG x 1,000,000`.

## Changing the line layout picture

1. Replace `assets/layout/line_layout_source.png`.
2. Update the station centres in `STATIONS` and the point mapping in `POINTS` (`tools/make_layout_assets.py`),
   and `POINT_STATIONS` in `tools/build_views.py`.
3. Run `python3 tools/make_layout_assets.py` then `python3 tools/build_views.py`.

---

# Staging and Shipping Dashboard (Smart TV)

![preview](docs/staging_dashboard_preview.png)

*Preview rendered from the view JSON with sample data.*

| Page | View | Used on |
|---|---|---|
| `/staging` | `StagingShipping/Dashboard` | Smart TV, 1920 x 1080. **Shipping Monitoring** and **Truck Monitoring** on one screen |
| `/staging/hmi` | `StagingShipping/HMI` | HMI / tablet: Truck Arrive / Truck Departure buttons |
| `/staging/plan` | `StagingShipping/PlanEditor` | PC: add / edit / delete trucks and plan times |

| Path | What |
|---|---|
| `ignition/script-python/staging/data` | Logic (`staging.data.*`): status, stamping actual times, plan save |
| `tags/StagingShipping_tags.json` | Tags to import into the `default` provider (the script also creates them on first use) |
| `tools/build_staging_views.py` | Generator for the views. Edit here, then run `python3 tools/build_staging_views.py` |

## How it works

- **Shipping Monitoring**: Truck No., Customer, Staging / Shipping / Loading with Plan (window) and Actual.
  Actual comes from the PLC sensors (#1 Staging, #2 Shipping, #3 Loading). The yellow box border shows the
  status against the plan window (green On time, red Delay, blue Advance).
- **Truck Monitoring**: Truck Arrive and Truck Departure, Plan and Actual, and a Status for each:
  - **On time**: actual within plan +/- tolerance (`ToleranceMin`, default 0 = same minute)
  - **Delay**: actual later than plan, or no actual yet and the plan time has passed (dashed outline)
  - **Advance**: actual earlier than plan
  - **Waiting**: no actual yet, plan time not reached
- Actual times are set by a rising edge on a trigger tag. The time goes to the **next truck** that has none yet
  (Departure: the first truck that arrived and has not left).

| Tag (`[default]StagingShipping/...`) | Source | Sets |
|---|---|---|
| `PLC/StagingDone` | Sensor #1 | Staging actual |
| `PLC/ShippingDone` | Sensor #2 | Shipping actual |
| `PLC/LoadingDone` | Sensor #3 | Loading actual |
| `HMI/TruckArrive` | HMI button | Truck Arrive actual |
| `HMI/TruckDeparture` | HMI button | Truck Departure actual |
| `Schedule` | dataset | Plan + actual for each truck |
| `ToleranceMin` | memory | On-time tolerance in minutes |
| `ScheduleDate` | memory | Actual times are cleared automatically when the date changes |

## Setup

1. Import the project (see Install above).
2. **Gateway → Config → Gateway Settings → Gateway Scripting Project** = this project
   (the tag scripts call `staging.data.onTrigger`).
3. Designer → Tag Browser → Import Tags → `tags/StagingShipping_tags.json` into `[default]`.
4. Connect the PLC: change the five trigger tags to **OPC** tags with the PLC addresses (keep the value-change
   script). The PLC sends a pulse (0 → 1). After handling it the script writes the bit back to 0
   (`AUTO_RESET_TRIGGER` in `staging.data`).
5. On the Smart TV open `http://<gateway>:8088/data/perspective/client/<Project>/staging` (full screen / kiosk).

## ภาษาไทย (สรุป)

- จอ TV หน้า `/staging` แสดง 2 Dashboard ในจอเดียว: **Shipping Monitoring** และ **Truck Monitoring**
- Truck Monitoring แสดงสถานะ **On time / Delay / Advance** แยกของ Truck Arrive และ Truck Departure
- เวลา Truck Arrive / Truck Departure ได้จากการกดปุ่มบน HMI (tag `HMI/TruckArrive`, `HMI/TruckDeparture`)
  หรือกดจากหน้า `/staging/hmi`
- เวลา Actual ของ Staging / Shipping / Loading มาจาก PLC (Sensor #1, #2, #3)
- หน้า `/staging/plan` ใช้ **เพิ่ม / แก้ไข / ลบแถว (รถ)** สลับลำดับ และ **ปรับเวลา Plan** ของแต่ละจุด แล้วกด Save plan
  ตั้งค่า tolerance ของ On time ได้ และกด Clear actual times เพื่อเริ่มวันใหม่ (ระบบล้างให้อัตโนมัติเมื่อขึ้นวันใหม่)
