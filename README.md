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

In Progress

- [x] Environment and infrastructure setup.
- [X] Raw data ingestion (Bronze Layer).
- [x] Data standardization and validation (Silver Layer).
- [x] Quarantine implementation.
- [x] Analytical data modeling (Gold Layer).
- [x] OEE calculations and validation.
- [ ] Downtime and quality analysis.
- [ ] IoT integration and micro-stoppage detection.
- [ ] Incremental processing and pipeline orchestration.
- [ ] Interactive Streamlit dashboard.
- [ ] Documentation and final project review.

### Project Scope

- Production performance monitoring across four packaging lines (L1–L4).
- Availability, Performance, and Quality (OEE) calculations.
- Downtime analysis and loss categorization.
- Product quality, rejection rates, and excess weight analysis.
- Detection of unreported machine micro-stoppages using IoT sensor data.
- Data quality management, validation, and quarantine processes.
- Automated and incremental data processing.

**Analysis Period:** November 2–14, 2026.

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

Records are evaluated in the order below. Each invalid record is assigned the first applicable rejection reason and moved to its corresponding quarantine table.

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

Additional handling:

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

> The next stage will create business-oriented analytical datasets from the validated Silver tables.

Planned deliverables:

- `gold.oee_linha_dia`: daily OEE metrics by production line, including Availability, Performance, Quality, and OEE.
- `gold.paradas_motivo`: downtime occurrences and total downtime duration by reason.
- Quality analysis datasets for rejection rates and excess product weight.
- IoT analysis to identify unreported machine micro-stoppages and investigate vibration patterns.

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
│   └── comunidados_logo.png
│
├── notebooks/
│   ├── bronze/
│   │   └── 01_bronze_ingestion.ipynb
│   ├── silver/
│   │   └── 01_silver_transformation.ipynb
│   └── gold/ 
│       └── 01_gold_oee.ipynb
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