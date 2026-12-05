#Call libraries
from datetime import datetime
from pyspark.sql import DataFrame
from pyspark.sql.functions import current_timestamp, input_file_name

#Configuration
CATALOG_NAME = "food_factory_analytics"
BRONZE_SCHEMA = "bronze"

VOLUME_PATH = (
    f"/Volumes/{CATALOG_NAME}/{BRONZE_SCHEMA}/raw_files/data"
)

SOURCE_CONFIG = {
    "products": {
        "path": f"{VOLUME_PATH}/cadastros/produtos.csv",
        "format": "csv",
    },
    "production_lines": {
        "path": f"{VOLUME_PATH}/cadastros/linhas.csv",
        "format": "csv",
    },
    "downtime_reasons": {
        "path": f"{VOLUME_PATH}/cadastros/motivos_parada.csv",
        "format": "csv",
    },
    "production_orders": {
        "path": f"{VOLUME_PATH}/mes/ordens_producao/*.csv",
        "format": "csv",
    },
    "downtimes": {
        "path": f"{VOLUME_PATH}/mes/paradas/*.csv",
        "format": "csv",
    },
    "quality_inspections": {
        "path": f"{VOLUME_PATH}/qualidade/inspecoes/*.csv",
        "format": "csv",
    },
    "iot_sensors": {
        "path": f"{VOLUME_PATH}/iot/sensores/*.jsonl",
        "format": "json",
    },
}