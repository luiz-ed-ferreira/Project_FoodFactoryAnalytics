#Initializers (bash)
    #->uvicorn api.main:streamlit_app --reload
    #->streamlit run streamlit_app/app.py

#----------------------------------------------------------

#Call libraries
import os
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from databricks import sql
from dotenv import load_dotenv

#Import the development-only OAuth token persistence
from databricks.sql.experimental.oauth_persistence import DevOnlyFilePersistence

#----------------------------------------------------------

#Configure the Streamlit page
st.set_page_config(
    page_title="Vale Norte Alimentos | Executive Dashboard",
    page_icon="🏭",
    layout="wide"
)

#----------------------------------------------------------

#Display a fixed dashboard header
st.markdown(
    """
    <style>
        .dashboard-header {
            position: fixed;
            top: 2.875rem;
            left: 0;
            right: 0;
            z-index: 999999;
            background: #262730;
            padding: 6px 5rem;
            border-bottom: 1px solid rgba(128, 128, 128, 0.25);
        }

        .dashboard-header h1 {
            margin: 0;
            padding: 2 0 0 0;
            font-size: 2.6rem;
        }

        .dashboard-header h2 {
            margin: 1px 0 0 0;
            padding: 0 0 0 0;
            font-size: 0.8rem;
        }

        .dashboard-header p {
            margin: 1px 0 0 0;
            padding: 0;
            font-size: 0.6rem;
            opacity: 0.7;
        }

        .stAppViewContainer .main .block-container {
            padding-top: 4rem;
        }
    </style>

    <div class="dashboard-header">
        <h1>🏭 Vale Norte Alimentos</h1>
        <h2><b>EXECUTIVE OPERATIONS DASHBOARD | NOVEMBER 2026</b> <p><i>Created by Luiz Eduardo Ferreira - Data Scientist & MLOps Engineer </i></p></h2>
        
    </div>
    """,
    unsafe_allow_html=True
)

#----------------------------------------------------------

#Load environment variables from the project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

#----------------------------------------------------------

#Notes: 
    #The file contains unencrypted OAuth tokens
    #It will be kept outside the repository, at ~/.config/food_factory_analytics/, with access restricted to your Linux user
    #This is a solution for local development, not for production

#Create a cached connection with persistent OAuth authentication
@st.cache_resource
def get_connection():

    #Define a private directory outside the project repository
    oauth_directory = Path.home() / ".config" / "food_factory_analytics"
    oauth_directory.mkdir(parents=True, exist_ok=True, mode=0o700)

    #Restrict directory access to the current Linux user
    os.chmod(oauth_directory, 0o700)

    #Define the local OAuth token storage
    token_file = oauth_directory / "databricks_oauth.json"

    #Restrict default file permissions for newly created files
    previous_umask = os.umask(0o077)

    try:
        #Connect to Databricks using persistent OAuth credentials
        connection = sql.connect(
            server_hostname=os.getenv("DATABRICKS_SERVER_HOSTNAME"),
            http_path=os.getenv("DATABRICKS_HTTP_PATH"),
            auth_type="databricks-oauth",
            experimental_oauth_persistence=DevOnlyFilePersistence(
                str(token_file)
            )
        )
    finally:
        #Restore the original process permissions
        os.umask(previous_umask)

    return connection

#----------------------------------------------------------

#Load a Gold table into a Pandas DataFrame
@st.cache_data(ttl=300)
def load_gold_table(table_name):

    #Get the cached Databricks connection
    connection = get_connection()

    #Execute the query and retrieve the results
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT * FROM {table_name}")

        rows = cursor.fetchall()
        columns = [column[0] for column in cursor.description]

    #Return the query results as a Pandas DataFrame
    return pd.DataFrame(rows, columns=columns)

#----------------------------------------------------------

#Load all Gold datasets into Pandas DataFrames
try:
    df_oee = load_gold_table(
        "food_factory_analytics.gold.oee_linha_dia"
    )

    df_downtime = load_gold_table(
        "food_factory_analytics.gold.paradas_motivo"
    )

    df_quality = load_gold_table(
        "food_factory_analytics.gold.qualidade_produto"
    )

    df_iot = load_gold_table(
        "food_factory_analytics.gold.iot_paradas_nao_apontadas"
    )

    #Confirm successful data retrieval
    st.success("Successfully connected to Databricks and loaded all Gold tables.")

    #Display OEE
    st.subheader("Datasets length")

    #Display loaded record counts
    columns = st.columns(4)

    datasets = [
        ("OEE", df_oee),
        ("Downtime", df_downtime),
        ("Quality", df_quality),
        ("IoT Downtime", df_iot)
    ]

    for column, (name, dataframe) in zip(columns, datasets):
        with column:
            st.metric(name, len(dataframe))

except Exception as error:
    # Display connection or query errors
    st.error(f"Unable to load dashboard data: {error}")
    st.stop()

#----------------------------------------------------------
#OEE Calculation and Consolidation
#----------------------------------------------------------

#Calculate consolidated OEE by production line
df_oee_complete = df_oee[
    df_oee["dia_completo"] == True
].copy()

#Aggregate production and time components by line
df_oee_by_line = (
    df_oee_complete
    .groupby("linha", as_index=False)
    .agg(
        planned_time_min=("planned_time_min", "sum"),
        operating_time_min=("operating_time_min", "sum"),
        theoretical_time_min=("tempo_teorico_min", "sum"),
        produced_quantity=("qtd_produzida", "sum"),
        approved_quantity=("qtd_aprovada", "sum")
    )
)

#Calculate OEE components
df_oee_by_line["availability_pct"] = (
    df_oee_by_line["operating_time_min"]
    / df_oee_by_line["planned_time_min"] * 100
)

df_oee_by_line["performance_pct"] = (
    df_oee_by_line["theoretical_time_min"]
    / df_oee_by_line["operating_time_min"] * 100
)

df_oee_by_line["quality_pct"] = (
    df_oee_by_line["approved_quantity"]
    / df_oee_by_line["produced_quantity"] * 100
)

#Calculate consolidated OEE
df_oee_by_line["oee_pct"] = (
    df_oee_by_line["availability_pct"]
    * df_oee_by_line["performance_pct"]
    * df_oee_by_line["quality_pct"] / 10000
)

#Display consolidated OEE results
st.subheader("OEE by Production Line")

st.dataframe(
    df_oee_by_line[
        [
            "linha",
            "availability_pct",
            "performance_pct",
            "quality_pct",
            "oee_pct"
        ]
    ].round(2),
    use_container_width=True,
    hide_index=True
)

#----------------------------------------------------------
#Downtime Pareto Calculation and Consolidation
#----------------------------------------------------------

#Prepare downtime Pareto analysis
df_downtime_pareto = (
    df_downtime
    .sort_values("tempo_perdido_min", ascending=False)
    .copy()
)

#Calculate total downtime
total_downtime_min = df_downtime_pareto["tempo_perdido_min"].sum()

#Calculate participation and cumulative percentages
df_downtime_pareto["participacao_pct"] = (
    df_downtime_pareto["tempo_perdido_min"]
    / total_downtime_min * 100
)

df_downtime_pareto["acumulado_pct"] = (
    df_downtime_pareto["participacao_pct"].cumsum()
)

fig_pareto = go.Figure()

#Add downtime bars
fig_pareto.add_trace(
    go.Bar(
        x=df_downtime_pareto["motivo"],
        y=df_downtime_pareto["tempo_perdido_min"],
        name="Downtime (min)",
        yaxis="y"
    )
)

#Add cumulative percentage line
fig_pareto.add_trace(
    go.Scatter(
        x=df_downtime_pareto["motivo"],
        y=df_downtime_pareto["acumulado_pct"],
        name="Cumulative (%)",
        mode="lines+markers+text",
        text=df_downtime_pareto["acumulado_pct"].round(1).astype(str) + "%",
        textposition="top center",
        yaxis="y2"
    )
)

#Configure chart layout
fig_pareto.update_layout(
    title="Downtime Pareto by Reason",
    xaxis_title="Downtime Reason",
    yaxis=dict(
        title="Lost Time (minutes)",
        rangemode="tozero"
    ),
    yaxis2=dict(
        title="Cumulative Percentage",
        overlaying="y",
        side="right",
        range=[0, 110],
        ticksuffix="%"
    ),
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="right",
        x=1
    ),
    height=450,
    margin=dict(l=20, r=50, t=80, b=100)
)

#Display Pareto chart
st.subheader("Downtime Pareto")
st.plotly_chart(fig_pareto, use_container_width=True)

#Display supporting data
with st.expander("View downtime details"):
    st.dataframe(
        df_downtime_pareto[
            [
                "cod_motivo",
                "motivo",
                "quantidade_paradas",
                "tempo_perdido_min",
                "participacao_pct",
                "acumulado_pct"
            ]
        ].round(2),
        use_container_width=True,
        hide_index=True
    )

#----------------------------------------------------------
#Quality Calculation and Consolidation
#----------------------------------------------------------

#Prepare product quality indicators
df_quality_analysis = df_quality.copy()

#Calculate inspection rejection rate
df_quality_analysis["rejection_rate_pct"] = (
    df_quality_analysis["rejected_inspections"]
    / df_quality_analysis["total_inspections"] * 100
)

#Sort products by inspection rejection rate
df_quality_rejection = (
    df_quality_analysis
    .sort_values("rejection_rate_pct", ascending=False)
    .copy()
)

#Sort products by excess weight
df_quality_excess = (
    df_quality_analysis
    .sort_values("excesso_peso_kg", ascending=False)
    .copy()
)

#Identify the products with the highest quality impact
highest_rejection = df_quality_rejection.iloc[0]
highest_excess = df_quality_excess.iloc[0]

#Calculate overall quality indicators
total_excess_weight = df_quality_analysis["excesso_peso_kg"].sum()

total_inspections = df_quality_analysis["total_inspections"].sum()
total_rejected_inspections = df_quality_analysis["rejected_inspections"].sum()

overall_rejection_rate = (
    total_rejected_inspections / total_inspections * 100
)

#Display quality indicators
st.subheader("Product Quality")

quality_columns = st.columns(3)

with quality_columns[0]:
    st.metric(
        "Overall Inspection Rejection Rate",
        f"{overall_rejection_rate:.2f}%"
    )

with quality_columns[1]:
    st.metric(
        "Highest Rejection Rate",
        f"{highest_rejection['rejection_rate_pct']:.2f}%",
        highest_rejection["sku"]
    )

with quality_columns[2]:
    st.metric(
        "Total Excess Weight",
        f"{total_excess_weight:,.2f} kg"
    )

#Display product quality charts
quality_chart_columns = st.columns(2)

with quality_chart_columns[0]:
    st.caption("Inspection Rejection Rate by Product")

    st.bar_chart(
        df_quality_rejection.set_index("sku")["rejection_rate_pct"],
        horizontal=True
    )

with quality_chart_columns[1]:
    st.caption("Excess Weight by Product (kg)")

    st.bar_chart(
        df_quality_excess.set_index("sku")["excesso_peso_kg"],
        horizontal=True
    )

#Display the highest excess weight product
st.info(
    f"Highest excess weight: {highest_excess['sku']} "
    f"({highest_excess['excesso_peso_kg']:,.2f} kg)"
)

#Display detailed product quality data
with st.expander("View product quality details"):
    st.dataframe(
        df_quality_analysis[
            [
                "sku",
                "descricao",
                "total_inspections",
                "rejected_inspections",
                "rejection_rate_pct",
                "excesso_peso_kg"
            ]
        ].sort_values("rejection_rate_pct", ascending=False).round(2),
        use_container_width=True,
        hide_index=True
    )

#----------------------------------------------------------
#IoT downtime indicators Calculation and Consolidation
#----------------------------------------------------------

# Prepare unreported IoT downtime indicators
df_iot_analysis = df_iot.copy()

#Convert duration fields to numeric values
numeric_columns = [
    "duracao_minutos",
    "order_overlap_minutes",
    "outside_order_minutes"
]

for column in numeric_columns:
    df_iot_analysis[column] = pd.to_numeric(
        df_iot_analysis[column],
        errors="coerce"
    ).fillna(0)

#Calculate overall IoT downtime indicators
total_unreported_events = len(df_iot_analysis)

total_estimated_minutes = df_iot_analysis["duracao_minutos"].sum()

total_order_overlap = df_iot_analysis["order_overlap_minutes"].sum()

total_outside_orders = df_iot_analysis["outside_order_minutes"].sum()

#Calculate the percentage of estimated time during active orders
order_overlap_pct = (
    total_order_overlap / total_estimated_minutes * 100
    if total_estimated_minutes > 0 else 0
)

#Display IoT indicators
st.subheader("Unreported IoT Downtime")

iot_columns = st.columns(4)

with iot_columns[0]:
    st.metric(
        "Unreported Events",
        f"{total_unreported_events:,}"
    )

with iot_columns[1]:
    st.metric(
        "Estimated Downtime",
        f"{total_estimated_minutes:,.0f} min"
    )

with iot_columns[2]:
    st.metric(
        "During Active Orders",
        f"{total_order_overlap:,.0f} min",
        f"{order_overlap_pct:.1f}% of estimated time"
    )

with iot_columns[3]:
    st.metric(
        "Outside Active Orders",
        f"{total_outside_orders:,.0f} min"
    )

#Aggregate estimated downtime by production line
df_iot_by_line = (
    df_iot_analysis
    .groupby("linha", as_index=False)
    .agg(
        unreported_events=("event_group", "count"),
        estimated_minutes=("duracao_minutos", "sum"),
        order_overlap_minutes=("order_overlap_minutes", "sum"),
        outside_order_minutes=("outside_order_minutes", "sum")
    )
    .sort_values("estimated_minutes", ascending=False)
)

#Display IoT downtime by production line
st.caption("Estimated Unreported Downtime by Production Line")

st.bar_chart(
    df_iot_by_line.set_index("linha")[
        ["order_overlap_minutes", "outside_order_minutes"]
    ],
    stack=True
)

#Display detailed IoT events
with st.expander("View unreported IoT events"):
    st.dataframe(
        df_iot_analysis[
            [
                "linha",
                "event_group",
                "inicio_evento",
                "duracao_minutos",
                "order_overlap_minutes",
                "outside_order_minutes",
                "production_order_ids"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

#Display methodology note
st.caption(
    "Note: IoT downtime values are estimates derived from zero-speed sensor readings. "
    "They represent events without corresponding MES downtime records and should not "
    "be interpreted as confirmed physical downtime."
)