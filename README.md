# Project Food Factory – Comunidados November 2026 Data Analysis Challenge

### Project Overview

<p align="center">
  <img src="img/comunidados_logo.png" alt="Comunidados Logo" height="200" width="300">
</p>

> The **Food Factory OEE Analytics** project aims to develop an end-to-end data analytics solution for a fictional food manufacturing company, **Vale Norte Alimentos**.

> The company operates four packaging lines and faces challenges consolidating production, downtime, quality inspection, and machine sensor data from multiple systems. The main objective is to establish a single source of truth capable of transforming shop-floor records into reliable operational indicators for management decision-making.

> The project covers the complete data pipeline, from raw data ingestion and data quality validation to analytical datasets and interactive dashboards.

### Business Questions

1. What is the Overall Equipment Effectiveness (OEE) of each production line?
2. Which downtime reasons account for the greatest production losses?
3. Which products have the highest rejection rates, and how much excess product weight is generated?
4. How much machine downtime remains unreported in the production system?

### Project Status & Improvements

Completed [Approved]

- [x] Environment and infrastructure setup.
- [X] Raw data ingestion (Bronze Layer).
- [x] Data standardization and validation (Silver Layer).
- [x] Quarantine implementation.
- [x] Gold analytical logic and indicator development.
- [x] OEE calculations and validation.
- [X] Downtime and quality analysis.
- [x] IoT integration and micro-stoppage detection.
- [x] Gold Delta table persistence and final validation.
- [x] Define the executive dashboard scope and business questions.
- [x] Define the local Streamlit and Databricks architecture.
- [x] Configure Databricks SQL Warehouse access.
- [x] Implement the Streamlit application structure.
- [x] Implement pipeline orchestration using Databricks Jobs.
- [x] Documentation and final project review.

### Project Scope

- Production performance monitoring across four packaging lines (L1–L4).
- Availability, Performance, and Quality (OEE) calculations.
- Downtime analysis and loss categorization.
- Product quality, rejection rates, and excess weight analysis.
- Detection of unreported machine micro-stoppages using IoT sensor data.
- Data quality management, validation, and quarantine processes.
- Automated and incremental data processing.

***Analysis Period:** November 2–14, 2026.*

### Data Sources

> The project uses seven datasets distributed across four operational systems.

| Dataset | Source System | Format | Description |
|---|---|---|---|
| `ordens_producao` | MES | CSV | Production orders |
| `paradas` | MES | CSV | Machine downtime records |
| `inspecoes` | Laboratory | CSV | Quality inspection samples |
| `sensores` | IoT | JSONL | Machine sensor readings |
| `produtos` | ERP | CSV | Product master data |
| `linhas` | ERP | CSV | Production line registry |
| `motivos_parada` | ERP | CSV | Downtime reason registry |

> The dataset covers four packaging lines, producing biscuits, pasta, and powdered chocolate products.

#### Data Processing Considerations

- Brazilian data format: semicolon-separated CSV files, decimal commas, and day/month/year dates.
- Different time zones: MES and laboratory records use Brasília time, while IoT sensor timestamps are in UTC.
- Daily files: operational datasets are delivered as separate daily files, while ERP registries are provided as consolidated files.
- File resubmissions: some MES production order files were corrected and resent, requiring version management.

### 🥉 Bronze Layer – Raw Data Ingestion

> The Bronze layer stores the source data in its original form, preserving ingestion metadata for traceability.

#### Implementation

- Created the `food_factory_analytics` catalog and the `bronze`, `silver`, and `gold` schemas.
- Created a Unity Catalog Volume at `food_factory_analytics.bronze.raw_files` to store the source files.
- Uploaded all 53 source files to the Volume.
- Read CSV files using the semicolon (`;`) delimiter and UTF-8 encoding. CSV columns were initially loaded as strings to avoid incorrect type inference with Brazilian numeric and date formats.
- Read IoT files in JSON Lines format.
- Added `_source_file` using the Unity Catalog-compatible `_metadata.file_path` metadata field.
- Added `_ingested_at` using the Spark `current_timestamp()` function.
- Persisted the seven ingested datasets as Delta tables.

#### Bronze Tables

| Delta Table | Source Dataset | Records |
|---|---|---:|
| `bronze.products` | `produtos` | 11 |
| `bronze.production_lines` | `linhas` | 4 |
| `bronze.downtime_reasons` | `motivos_parada` | 9 |
| `bronze.production_orders` | `ordens_producao` | 159 |
| `bronze.downtimes` | `paradas` | 269 |
| `bronze.quality_inspections` | `inspecoes` | 1,305 |
| `bronze.iot_sensors` | `sensores` | 45,961 |
| **Total** | | **47,718** |

#### Bronze Validation

- Confirmed the expected record count for all seven datasets.
- Confirmed that the 53 source files were represented in the ingestion metadata.
- Checked that `_ingested_at` contained no null values.
- Verified the Delta tables in the Bronze schema.

### 🥈 Silver Layer – Data Standardization and Quality

> The Silver layer standardizes source fields, converts data types, removes duplicate records, applies business validation rules, and separates invalid records into quarantine tables.

#### Standardization and Transformation

- Standardized identifiers and text fields by trimming whitespace and applying uppercase where appropriate.
- Converted numeric fields to appropriate numeric types.
- Parsed Brazilian date and timestamp formats.
- Converted comma decimal separators to decimal points before casting laboratory inspection weights.
- Configured the Spark session timezone to `America/Sao_Paulo` before parsing local MES and laboratory timestamps.
- Parsed IoT timestamps containing the UTC `Z` suffix, preserving the correct instant and displaying the values in Brasília local time.
- Removed exact duplicate business records while excluding ingestion metadata from the deduplication comparison.
- For production orders, retained the latest version per `id_ordem`, based on the greatest `atualizado_em` value.

#### Data Quality Rules

> Records are evaluated in the order below. Each invalid record is assigned the first applicable rejection reason and moved to its corresponding quarantine table.

| Dataset | Rule | Validation |
|---|---|---|
| Production orders | R1 | Production line does not exist in the line registry. |
| Production orders | R2 | SKU does not exist in the product registry. |
| Production orders | R3 | End timestamp is less than or equal to start timestamp. |
| Production orders | R4 | Produced quantity is negative. |
| Production orders | R5 | Rejected quantity is negative or greater than produced quantity. |
| Downtimes | P1 | Production line does not exist in the line registry. |
| Downtimes | P2 | Downtime reason code does not exist in the reason registry. |
| Downtimes | P3 | End timestamp is less than or equal to start timestamp. |
| Quality inspections | I1 | Referenced production order is not valid in Silver. |
| Quality inspections | I2 | Average measured weight is null or less than or equal to zero. |
| IoT sensors | S1 | Sensor speed is null. |

**Additional handling:**

- Negative sensor temperatures are converted to null without removing the corresponding sensor readings.
- Zero-speed sensor readings are retained because they are relevant to the later detection of unreported machine micro-stoppages.
- Quality inspections referencing quarantined production orders are also quarantined through referential validation.

#### Silver Tables and Validation Results

| Delta Table | Valid Records | Quarantined Records |
|---|---:|---:|
| `silver.products` | 11 | – |
| `silver.production_lines` | 4 | – |
| `silver.downtime_reasons` | 9 | – |
| `silver.production_orders` | 126 | 9 |
| `silver.downtimes` | 259 | 4 |
| `silver.quality_inspections` | 1,188 | 102 |
| `silver.iot_sensors` | 45,776 | 42 |
| **Total** | **47,373** | **157** |

> The totals above represent the seven main Silver datasets and their corresponding quarantined records. Reference datasets did not generate quarantine records.

#### Quarantine Breakdown

| Quarantine Table | Records | Rejection Reasons |
|---|---:|---|
| `silver.quarantine_production_orders` | 9 | R1: 1, R2: 2, R3: 2, R4: 2, R5: 2 |
| `silver.quarantine_downtimes` | 4 | P2: 2, P3: 2 |
| `silver.quarantine_quality_inspections` | 102 | I1: 96, I2: 6 |
| `silver.quarantine_iot_sensors` | 42 | S1: 42 |
| **Total** | **157** | |

#### Silver Validation Summary

- Reconciled processed, valid, and quarantined records for each transformed dataset.
- Checked reference data for null identifiers, duplicate identifiers, invalid numeric values, and invalid shift intervals.
- Confirmed that all product production-line references matched the production-line registry.
- Confirmed that the 84 negative IoT temperature readings were converted to null and remained in the valid Silver sensor dataset.
- Confirmed that the 42 sensor records with null speed were quarantined, while zero-speed readings were retained.
- Persisted the seven main Silver Delta tables and four quarantine Delta tables.

### 🥇 Gold Layer - Analytics

> The Gold layer transforms validated Silver datasets into business-oriented analytical metrics to support production efficiency, downtime management, and quality monitoring.

- The first analytical notebook, `01_gold_oee_downtime.ipynb`, implements OEE analysis and downtime Pareto
- The second analytical notebook, `02_gold_iot_analysis.ipynb`, implements IoT sensors analysis and product quality analyses.

#### Overall Equipment Effectiveness (OEE)

**OEE was calculated using three performance indicators:**

- **Availability:** Operating Time / Planned Production Time.
- **Performance:** Theoretical Production Time / Operating Time.
- **Quality:** Approved Quantity / Produced Quantity.

**OEE is calculated as:**

`OEE = Availability × Performance × Quality`

Business rules:
- Production shifts run from 06:00 to 22:00 (960 minutes).
- Scheduled downtime is excluded from planned production time.
- Only downtime classified as impacting OEE is considered production loss.
- Incomplete production days are retained but excluded from OEE calculations.
- Consolidated indicators are calculated from aggregated times and quantities, rather than averaging daily percentages.

**Consolidated OEE results:**

| Production Line | Complete Days | Availability | Performance | Quality | OEE |
|---|---:|---:|---:|---:|---:|
| L1 | 9 | 93.13% | 94.20% | 97.62% | 85.64% |
| L2 | 9 | 91.82% | 88.55% | 98.08% | 79.75% |
| L3 | 11 | 87.99% | 92.26% | 98.26% | 79.77% |
| L4 | 10 | 88.18% | 96.29% | 98.52% | 83.66% |

**The analysis identified different operational improvement opportunities:**

- L2: lowest performance (88.55%).
- L3: lowest availability (87.99%).
- L1: highest consolidated OEE (85.64%).

> Daily validation covered 48 line/date records, including 39 complete and 9 incomplete production days. No invalid time calculations or OEE components above 100% were identified.

#### Downtime Analysis

> Downtime occurrences were analyzed using the ERP downtime reason registry. Only events classified as impacting OEE (`entra_no_oee = 'S'`) were included in the Pareto analysis.

**Downtime Pareto results:**

<p align="center">
  <img src="img/downtime_pareto.png" alt="Downtime Pareto">
</p>

| Code | Downtime Reason | Lost Time (min) | Contribution | Cumulative |
|---|---|---:|---:|---:|
| M10 | Product Changeover (Setup) | 1,925 | 46.11% | 46.11% |
| M20 | Mechanical Breakdown | 795 | 19.04% | 65.15% |
| M11 | Machine Adjustment | 520 | 12.46% | 77.60% |
| M30 | Packaging Shortage | 460 | 11.02% | 88.62% |
| M31 | Raw Material Shortage | 245 | 5.87% | 94.49% |
| M40 | Waiting for Quality Release | 140 | 3.35% | 97.84% |
| M21 | Electrical Failure | 90 | 2.16% | 100.00% |

*Total OEE-impacting downtime: **4,175 minutes**.*

> Product changeovers account for 46.11% of total downtime. The four leading causes represent 88.62% of accumulated losses, highlighting setup reduction, maintenance, and material availability as improvement opportunities.

#### Product Quality Analysis

> Quality indicators were calculated by production order and consolidated by product SKU, combining production quantities, valid quality inspections, and nominal product weights.

**The analysis includes:**

- Produced and rejected quantities.
- Scrap rate by product.
- Average inspected weight compared with nominal weight.
- Estimated excess product weight in kilograms.
- Inspection coverage by production order.

> All 11 products achieved 100% inspection coverage across their valid production orders.

**Key findings from the validated analysis:**

<p align="center">
  <img src="img/rej_by_prod.png" alt="Rejection by Product">
</p>

| Indicator | Product | Result |
|---|---|---:|
| Highest rejection rate | BIS-REC-CHOC-90 - 90 g Chocolate Sandwich Biscuit | 10.53% (12 rejected / 114 inspected) |

<p align="center">
  <img src="img/products.png" alt="Products">
</p>

- Estimated excess product weight: **9,375.4 kg** across the analyzed production.
- Excess weight is estimated using the difference between average inspected weight and nominal product weight, multiplied by the approved production quantity.
- Rejection rate and excess weight are different quality dimensions and should be presented separately in the dashboard.

<p align="center">
  <img src="img/scrap_rate.png" alt="Scrap Rate">
</p>

#### IoT Sensor Analysis and Unreported Stoppages

> The notebook `02_gold_iot_analysis.ipynb` integrates zero-speed sensor events with MES downtime records and production orders. The results are estimates based on sensor sampling and event-grouping rules; they should not be interpreted as confirmed downtime causes without operational validation.

**Sensor sampling validation:**

- 45,776 valid IoT readings were analyzed across the four production lines.
- The nominal sampling interval is 60 seconds.
- 45,424 intervals were exactly 60 seconds; 304 intervals were 120 seconds.
- Longer intervals were primarily explained by expected non-production periods: overnight and weekend gaps.

**Vibration before mechanical breakdown:**

<p align="center">
  <img src="img/vibration_trend.png" alt="Vibration Trend">
</p>

- 25 MES mechanical breakdown events (reason M20) were analyzed.
- Mean vibration in the 30-minute window before breakdown, considering readings while the line was running: **4.25 mm/s**.
- Mean vibration during normal operation: **2.43 mm/s**.
- This is an observed association and a potential predictive-maintenance signal, not evidence of causality.

**Zero-speed events and MES reconciliation:**

- 7,289 zero-speed readings were grouped into 706 events.
- Estimated total duration across these events: 7,339 minutes.
- After matching events against MES downtime intervals:
  - 256 events were fully covered by MES downtime records (6,230 estimated minutes).
  - 3 events were partially covered (82 estimated minutes, of which 70 minutes overlapped MES records).
  - 447 events had no overlap with MES downtime records, totaling **1,027 estimated minutes**.
- The 447 events without MES overlap were further compared with production order intervals:
  - 412 events and **959 minutes** occurred within active production orders.
  - 35 events and **68 minutes** occurred outside active production order intervals.
- The 959 minutes are the strongest indicator of zero-speed time during active production without a corresponding MES downtime record. They remain estimated sensor-based events, not confirmed stoppage duration.
- The 68 minutes outside active orders are kept separate because they may relate to gaps between orders or other operating conditions.
- Partially reported events are also kept separate; their 12 uncovered minutes are not added to the 1,027-minute no-overlap total.

> Event duration is estimated from the first and last zero-speed readings, adding one nominal 60-second sampling interval. Because events can contain 120-second sampling gaps, this method is an estimate and may not represent the exact physical stoppage duration.

#### Gold Analytical Deliverables

> The four Gold analytical datasets have been persisted as Delta tables in Unity Catalog and successfully validated through readback checks.

| Delta Table | Granularity | Records | Description | Status |
|---|---|---:|---|---|
| `gold.oee_linha_dia` | Production line / day | 48 | Daily OEE metrics, production quantities, and downtime indicators | Validated |
| `gold.paradas_motivo` | Downtime reason | 7 | Downtime occurrences, lost time, and Pareto contribution | Validated |
| `gold.qualidade_produto` | Product SKU | 11 | Production scrap, inspection rejection rate, inspection coverage, and excess weight | Validated |
| `gold.iot_paradas_nao_apontadas` | IoT event | 447 | Zero-speed events without corresponding MES downtime records, including production-order reconciliation | Validated |

All four tables are stored in the `food_factory_analytics.gold` schema.

**Integrated validation results:**

- OEE: 48 line/day records, including 39 complete and 9 incomplete production days. Incomplete days retain null OEE values.
- Downtime: 203 OEE-impacting events, totaling 4,175 minutes of production losses.
- Quality: 2,790,660 units produced, 56,647 production rejects, 1,188 valid inspections, and 9,375.38 kg of estimated excess product weight.
- IoT: 447 unreported zero-speed events, representing 1,027 estimated minutes. Of these, 959 minutes overlapped active production orders, while 68 minutes occurred outside production-order intervals.

##### IoT Sensor Analysis

> The `02_gold_iot_analysis.ipynb` notebook integrates industrial sensor readings with MES downtime and production-order records to identify potential unreported machine stoppages.

**Key findings:**

- Analyzed 45,776 valid IoT sensor readings across four production lines.
- Identified 25 mechanical breakdown events (M20) with higher average vibration during the 30-minute period before the reported breakdown: 4.25 mm/s versus 2.43 mm/s during normal operation.
- Detected 447 zero-speed events without corresponding MES downtime records.
- Estimated 1,027 minutes across these events, including 959 minutes overlapping active production orders and 68 minutes outside production-order intervals.
- Identified 3 partially reported events, with 82 estimated minutes, 70 minutes overlapping reported downtime, and 12 minutes not covered by MES records.

> **Important:** IoT zero-speed intervals are sensor-based estimates and do not independently confirm physical machine stoppages. The 959 minutes overlapping active production orders represent potential unreported production interruptions, not confirmed downtime. Partially reported events are tracked separately and are not included in the 1,027-minute total.

##### Gold Layer Validation

> An integrated validation notebook, `03_gold_validation.ipynb`, was created to inspect the persisted Gold tables and verify their analytical consistency.

Validation covered:

- Record counts and expected table schemas.
- Uniqueness of analytical keys and event identifiers.
- Null values in mandatory fields.
- OEE calculation rules for complete and incomplete production days.
- Downtime event and duration reconciliation.
- Product quality and inspection totals.
- IoT event status and production-order overlap reconciliation.

> All four Gold tables passed the integrated validation checks and their persisted results matched the previously calculated analytical metrics.

### Streamlit Executive Dashboard

The project will include a lightweight, single-page executive dashboard developed with Streamlit and executed locally on the developer's machine (WSL2 / Ubuntu).

The dashboard will consume the analytical datasets persisted in the Databricks Gold layer, providing management with direct answers to the four main business questions (mockup include):

1. **What is the OEE of each production line?**
   - Consolidated OEE by production line.
   - Comparison of operational efficiency across lines.

<p align="center">
  <img src="img/mockup_1.png" alt="Mockup">
</p>

2. **Which downtime reasons account for the greatest production losses?**
   - Downtime Pareto analysis.
   - Lost production time by downtime reason.

3. **Which products have the highest quality issues and excess weight?**
   - Production rejection rates.
   - Inspection rejection rates.
   - Excess product weight.

4. **How much downtime is not reported in the production management system (MES)?**
   - Estimated unreported downtime events detected through IoT sensor readings.
   - Estimated duration of events without corresponding MES records.
   - Reconciliation with active production orders.

<p align="center">
  <img src="img/mockup_2.png" alt="Mockup">
</p>

#### Final Version Streamlit Executive Dashboard

<p align="center">
  <img src="img/streamlit_1.png" alt="Streamlit">
  <img src="img/streamlit_2.png" alt="Streamlit">
  <img src="img/streamlit_3.png" alt="Streamlit">
</p>

#### Application Architecture

The application will follow a separation-of-concerns approach:

- **Databricks:** Responsible for data ingestion, transformation, business rules, analytical calculations, and Gold table persistence.
- **Databricks Jobs:** Responsible for future pipeline orchestration and scheduled execution.
- **Databricks SQL Warehouse:** Provides SQL access to the published Gold datasets.
- **Streamlit:** Runs locally on the developer's machine and retrieves analytical data from Databricks to render the executive dashboard.

#### Data Flow

```text
Source Files
    |
    v
Databricks Data Pipeline
    |
    v
Bronze Layer
    |
    v
Silver Layer
    |
    v
Gold Layer (Delta Tables)
    |
    v
Databricks Jobs
    | 
    v
Databricks SQL Warehouse
    |
    v
Local Streamlit Application
    |
    v
Single-Page Executive Dashboard
```

#### Technical Design Principles

- Keep data processing and business calculations within Databricks.
- Use the Gold layer as the single source of analytical data for the dashboard.
- Retrieve data through the Databricks SQL Connector for Python.
- Avoid duplicating business rules and KPI calculations in Streamlit.
- Keep the dashboard focused on the four management questions, avoiding unnecessary pages and visual complexity.
- Store connection credentials securely in local environment variables (`.env`) and exclude sensitive configuration files from version control.
- Keep data orchestration independent from dashboard execution.

### Databricks Jobs Orchestration

> The end-to-end data pipeline is orchestrated using **Databricks Jobs (Lakeflow Jobs)** with Serverless compute.

> The workflow consists of five notebook tasks organized through task dependencies:

1. **Bronze Ingestion** – Reads raw CSV and JSON files from the Unity Catalog Volume and persists the source datasets as Delta tables.
2. **Silver Transformation** – Applies data cleaning, deduplication, business validations, and quarantine rules.
3. **Gold OEE & Downtime** – Generates the daily OEE and downtime Pareto analytical tables.
4. **Gold IoT Analysis** – Processes unreported machine stoppages and product quality metrics.
5. **Gold Validation** – Validates the four persisted Gold tables through automated data quality checks.

> The two Gold processing tasks execute in parallel after Silver completes successfully. The final validation task starts only after both Gold tasks finish successfully.

**Execution flow:**

<p align="center">
  <img src="img/pipeline.png" alt="Pipeline">
</p>

> The final validation task includes 15 automated checks covering record uniqueness, null keys, business totals, inspection coverage, MES status consistency, and IoT duration reconciliation. Critical validation failures raise exceptions, causing the task and workflow to fail.

> The complete workflow was successfully executed and validated using Databricks Serverless compute.

> The pipeline is configured for manual execution. Scheduled execution is available but remains disabled.

### Criterion

> The project is structured around tree levels of technical complexity.

#### Basic Level

- Implement a Medallion Architecture (Bronze, Silver, and Gold).
- Ingest all source files while preserving original data, filenames, and ingestion timestamps.
- Standardize production line identifiers, dates, and numeric fields.
- Remove duplicate records and retain the latest version of each production order.
- Implement a quarantine layer to store invalid records along with their respective rejection reasons.
- Develop Gold analytical tables for daily OEE by production line and downtime analysis by reason.
- Calculate Availability, Performance, Quality, and Overall Equipment Effectiveness (OEE).
- Aggregate downtime occurrences and total downtime minutes by reason.
- Implement a fixed pipeline execution sequence with execution logs.
- Develop an interactive Streamlit dashboard featuring an OEE monitoring panel, downtime Pareto chart, and quality report.

#### Intermediate Level

- Implement a Medallion Architecture (Bronze, Silver, and Gold).
- Ingest and consolidate seven datasets from MES, Laboratory, IoT, and ERP systems.
- Standardize Brazilian date, numeric, and text formats.
- Handle duplicate files and retain the latest version of production orders.
- Implement data validation rules and a quarantine layer for invalid records.
- Build OEE indicators by production line and day.
- Analyze downtime by reason, including occurrence counts and total downtime minutes.
- Incorporate laboratory inspections into product quality and excess weight analyses.
- Identify incomplete production days and exclude them from reliable OEE comparisons.
- Ensure idempotent processing, preventing duplicate records across pipeline executions.
- Implement data quality tests for uniqueness, mandatory fields, and referential integrity.

#### Advanced Level

- Integrate IoT sensor readings with production and downtime records.
- Convert UTC timestamps into Brasília local time.
- Detect unreported machine micro-stoppages.
- Implement incremental data ingestion and processing.
- Orchestrate pipeline execution with execution logs.
- Investigate the relationship between machine vibration patterns and mechanical failures.

### Project Architecture

```text
Project_FoodFactoryAnalytics/
│
├── docs/
│   └── project/
│       ├── project_overview.txt
│       └── project_description.pdf
│
├── img/
│   ├── comunidados_logo.png
│   ├── downtime_pareto.png
│   ├── products.png
│   ├── mockup_1.png
│   ├── mockup_2.png
│   ├── rej_by_prod.png
│   ├── scrap_rate.png
│   └── vibration_trend.png
│
├── notebooks/
│   ├── bronze/
│   │   └── 01_bronze_ingestion.ipynb
│   ├── silver/
│   │   └── 01_silver_transformation.ipynb
│   └── gold/ 
│       ├── 01_gold_oee_downtime.ipynb
│       ├── 02_gold_iot_analysis.ipynb
│       └── 03_gold_validation.ipynb
│
├── streamlit_app/
│   └── app.py
│
├── sql/
│   └── catalog_schema_creation.sql
│
├── requirements.txt
├── README.md
└── .gitignore
```

> *The project structure will evolve as the data engineering and analytics components are implemented.*

### Prerequisites & Software

- Windows 11 with WSL2 (Linux/Ubuntu)
- Python 3.12.3
- PostgreSQL version 18.6
- Databricks Free Edition
- Databricks Jobs
- Delta Lake

> Attention! Consult the requirements.txt file for more information about python libraries used.

### Collaborators

<table>
  <tr>
    <td align="center">
      <a href="https://github.com/luiz-ed-ferreira" title="Luiz Eduardo">
        <img src="https://avatars3.githubusercontent.com/u/145693602" width="100px;" alt="Luiz Eduardo GitHub Profile"/><br>
        <sub><b>Luiz Eduardo</b></sub>
      </a>
    </td>
  </tr>
</table>