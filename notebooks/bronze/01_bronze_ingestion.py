#Bronze - Ingestion

#Call libraries
from datetime import datetime
from pyspark.sql import DataFrame
from pyspark.sql.functions import current_timestamp, input_file_name
from pyspark.sql.functions import count, countDistinct

#Function to read raw source files
def read_source(source_config: dict) -> DataFrame:
    """  Read raw source files and add ingestion metadata. """

    file_format = source_config["format"]
    file_path = source_config["path"]

    if file_format == "csv":
        dataframe = (
            spark.read
            .format("csv")
            .option("header", "true")
            .option("sep", ";")
            .option("encoding", "UTF-8")
            .option("inferSchema", "false")
            .load(file_path)
        )

    elif file_format == "json":
        dataframe = (
            spark.read
            .format("json")
            .load(file_path)
        )

    else:
        raise ValueError(
            f"Unsupported file format: {file_format}"
        )

    dataframe = (
        dataframe
        .withColumn("_source_file", dataframe["_metadata.file_path"])
        .withColumn("_ingested_at", current_timestamp())
        .drop("_metadata")
    )
    return dataframe

#Funtion to write bronze tables
def write_bronze_table(dataframe: DataFrame, table_name: str) -> None:
    """ Persist a raw DataFrame as a Bronze Delta table. """

    full_table_name = (
        f"{CATALOG_NAME}.{BRONZE_SCHEMA}.{table_name}"
    )

    (
        dataframe.write
        .format("delta")
        .mode("overwrite")
        .option("overwriteSchema", "true")
        .saveAsTable(full_table_name)
    )
    print(f"Table successfully created: {full_table_name}")

#Configuration for tables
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

#Tests for reading files
dataframes = {}
for source_name, source_config in SOURCE_CONFIG.items():
    print(f"Reading source: {source_name}")
    dataframe = read_source(source_config)
    dataframes[source_name] = dataframe
    print(f"Records: {dataframe.count()}")
    print("-" * 40)

#Execute the write function  
for source_name, dataframe in dataframes.items():
    write_bronze_table(
        dataframe=dataframe,
        table_name=source_name
    )

#Tests for writing tables
for source_name in SOURCE_CONFIG.keys():
    table_name = (
        f"{CATALOG_NAME}.{BRONZE_SCHEMA}.{source_name}"
    )

    dataframe = spark.table(table_name)

    total_records = dataframe.count()
    total_files = (
        dataframe
        .select("_source_file")
        .distinct()
        .count()
    )

    print(f"Table: {table_name}")
    print(f"Records: {total_records}")
    print(f"Source files: {total_files}")
    print(
        f"Null ingestion timestamps: "
        f"{dataframe.filter('_ingested_at IS NULL').count()}"
    )
    print("-" * 40)