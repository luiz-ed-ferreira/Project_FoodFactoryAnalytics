#Initializers (bash)
    #->uvicorn api.main:streamlit_app --reload
    #->streamlit run streamlit_app/app.py

#Call libraries
import os
from pathlib import Path
import pandas as pd
import streamlit as st
from databricks import sql
from dotenv import load_dotenv

#----------------------------------------------------------

#Configure the Streamlit page
st.set_page_config(
    page_title="Vale Norte Alimentos | Executive Dashboard",
    page_icon="🏭",
    layout="wide"
)

#----------------------------------------------------------

#Display the dashboard header
st.title("🏭 Vale Norte Alimentos")
st.caption("EXECUTIVE OPERATIONS DASHBOARD | NOVEMBER 2026")
st.write(
    "*Created by Luiz Eduardo Ferreira - Data Scientist & MLOps Engineer.* "
)

#----------------------------------------------------------

#Load environment variables from the project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

#----------------------------------------------------------

#Define the Gold tables used by the dashboard
GOLD_TABLES = {
    "OEE by Production Line": "food_factory_analytics.gold.oee_linha_dia",
    "Downtime by Reason": "food_factory_analytics.gold.paradas_motivo",
    "Product Quality": "food_factory_analytics.gold.qualidade_produto",
    "Unreported IoT Downtime": "food_factory_analytics.gold.iot_paradas_nao_apontadas"
}

#----------------------------------------------------------

#Create a cached connection to Databricks SQL Warehouse
@st.cache_resource
def get_connection():
    return sql.connect(
        server_hostname=os.getenv("DATABRICKS_SERVER_HOSTNAME"),
        http_path=os.getenv("DATABRICKS_HTTP_PATH"),
        auth_type="databricks-oauth"
    )

#----------------------------------------------------------

#Load a Gold table into a Pandas DataFrame
@st.cache_data(ttl=300)
def load_gold_table(table_name):
    connection = get_connection()

    #Execute the query and retrieve the result
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT * FROM {table_name}")
        rows = cursor.fetchall()
        columns = [column[0] for column in cursor.description]

    return pd.DataFrame(rows, columns=columns)

#----------------------------------------------------------

#Load all Gold datasets
try:
    gold_data = {
        name: load_gold_table(table_name)
        for name, table_name in GOLD_TABLES.items()
    }

    #Confirm successful data retrieval
    st.success("Successfully connected to Databricks and loaded all Gold tables.")

    #Display the number of records retrieved from each table
    st.subheader("Data Connectivity Validation")

    columns = st.columns(4)

    for column, (name, dataframe) in zip(columns, gold_data.items()):
        with column:
            st.metric(name, len(dataframe))

    #Display a preview of each dataset
    st.subheader("Gold Data Preview")

    for name, dataframe in gold_data.items():
        with st.expander(name):
            st.dataframe(dataframe, use_container_width=True)

except Exception as error:
    # Display connection or query errors
    st.error(f"Unable to load dashboard data: {error}")
    st.stop()