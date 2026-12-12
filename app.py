import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import hashlib
from datetime import datetime

st.set_page_config(layout="wide", page_title="Müügiandmete analüüs")

# Configure raw data URL
RAW_URL = "https://raw.githubusercontent.com/liiviteder-crypto/my-streamlit-app/main/muugiandmed_capstone.csv"

# 1. Data loading helper with caching
@st.cache_data(ttl=10)
def load_data_from_url(url):
    # Direct HTTP request; raises exception if connection fails
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    
    # Parse CSV
    df = pd.read_csv(url)
    df['Kuupäev'] = pd.to_datetime(df['Kuupäev'])
    
    # Calculate raw content hash
    content_hash = hashlib.sha256(response.content).hexdigest()
    return df, content_hash, datetime.now().strftime("%H:%M:%S")

# Initialize session states
if "data" not in st.session_state:
    try:
        df, h, t = load_data_from_url(RAW_URL)
        st.session_state.data = df
        st.session_state.hash = h
        st.session_state.last_checked = t
        st.session_state.fetch_time = t
        st.session_state.error = None
    except Exception as e:
        st.session_state.error = f"Viga andmete laadimisel: {e}"
        st.session_state.data = pd.DataFrame()
        st.session_state.hash = ""
        st.session_state.fetch_time = "N/A"

# Background checking fragment (runs every 15s to check for remote updates)
@st.fragment(run_every="15s")
def background_updater():
    try:
        # Check current remote file hash
        res = requests.get(RAW_URL, timeout=5)
        res.raise_for_status()
        current_hash = hashlib.sha256(res.content).hexdigest()
        st.session_state.last_checked = datetime.now().strftime("%H:%M:%S")
        
        if current_hash != st.session_state.hash:
            # New data detected -> Clear cache and schedule a rerun
            load_data_from_url.clear()
            df, h, t = load_data_from_url(RAW_URL)
            st.session_state.data = df
            st.session_state.hash = h
            st.session_state.fetch_time = t
            st.session_state.error = None
            st.rerun()
    except Exception as e:
        # On network/parsing error, indicate warning
        st.session_state.error = f"Automaatkontroll ebaõnnestus võrguvea tõttu: {e}"

background_updater()

# Header
st.title("📈 Müügiandmete Juhtpaneel")

# Error handling visualization
if st.session_state.error:
    st.error(st.session_state.error)

# Show Source Metadata
if not st.session_state.data.empty:
    st.caption(f"Allikas: GitHub Raw CSV | Viimane õnnestunud päring: {st.session_state.fetch_time} | Ridade arv: {len(st.session_state.data)} | Viimane taustakontroll: {st.session_state.last_checked}")
else:
    st.warning("Andmed puuduvad. Kontrolli võrguühendust või andmeallika URL-i.")
    st.stop()

df = st.session_state.data.copy()

# --- FILTER SECTION (Sidebar) ---
st.sidebar.header("Filtrid")

# Filter Reset Helper
if "reset_filters" not in st.session_state:
    st.session_state.reset_filters = False

def reset():
    st.session_state.reset_filters = True

st.sidebar.button("Lähtesta filtrid", on_click=reset)

# 1. Region Filter
regions = sorted(df['Piirkond'].dropna().unique().tolist())
if st.session_state.reset_filters:
    default_regions = regions
else:
    default_regions = regions
selected_regions = st.sidebar.multiselect("Vali piirkond(ad)", options=regions, default=default_regions, key="region_sel")

# 2. Date Filter
min_date = df['Kuupäev'].min().to_pydatetime()
max_date = df['Kuupäev'].max().to_pydatetime()

whole_period = st.sidebar.checkbox("Kogu periood", value=True, key="whole_period_chk")

if whole_period:
    start_date, end_date = min_date, max_date
else:
    start_date, end_date = st.sidebar.date_input(
        "Vali ajavahemik",
        value=[min_date, max_date],
        min_value=min_date,
        max_value=max_date,
        key="date_range_sel"
    )

# 3. Product Category Filter
categories = sorted(df['Tootekategooria'].dropna().unique().tolist())
if st.session_state.reset_filters:
    default_cats = categories
    st.session_state.reset_filters = False # complete reset state
else:
    default_cats = categories
selected_cats = st.sidebar.multiselect("Vali tootekategooria(d)", options=categories, default=default_cats, key="cat_sel")

# Force Manual Refresh button
if st.sidebar.button("Värskenda kohe (Tühjenda vahemälu)"):
    load_data_from_url.clear()
    df_new, h_new, t_new = load_data_from_url(RAW_URL)
    st.session_state.data = df_new
    st.session_state.hash = h_new
    st.session_state.fetch_time = t_new
    st.session_state.error = None
    st.rerun()

# Apply Filtering
filtered_df = df[
    (df['Piirkond'].isin(selected_regions)) &
    (df['Kuupäev'] >= pd.to_datetime(start_date)) &
    (df['Kuupäev'] <= pd.to_datetime(end_date)) &
    (df['Tootekategooria'].isin(selected_cats))
]

# Verification of empty data
if filtered_df.empty:
    st.info("Valitud filtritega andmed puuduvad! Palun muuda filtrite seadeid.")
    st.stop()

# --- KPI METRICS SECTION ---
kpi1, kpi2, kpi3 = st.columns(3)

total_sales = filtered_df['Müügisumma'].sum()
total_profit = filtered_df['Kasum'].sum()

if total_sales > 0:
    profit_margin = 100 * (total_profit / total_sales)
    profit_margin_str = f"{profit_margin:.2f}%"
else:
    profit_margin_str = "Ei saa arvutada"

with kpi1:
    st.metric(label="Müügisumma kokku", value=f"{total_sales:,.2f} €")
with kpi2:
    st.metric(label="Kasum kokku", value=f"{total_profit:,.2f} €")
with kpi3:
    st.metric(label="Kasumimarginaal", value=profit_margin_str)

st.markdown("---")

# --- PLOTLY CHARTS SECTION ---
col1, col2 = st.columns(2)

with col1:
    # Chart 1: Line Chart (Sales over Time)
    line_data = filtered_df.groupby('Kuupäev')['Müügisumma'].sum().reset_index().sort_values('Kuupäev')
    fig_line = px.line(
        line_data, x='Kuupäev', y='Müügisumma',
        title="Müügisumma muutus ajas",
        labels={'Kuupäev': 'Kuupäev', 'Müügisumma': 'Müügisumma (€)'}
    )
    st.plotly_chart(fig_line, use_container_width=True)

with col2:
    # Chart 2: Bar Chart (Sales by Category)
    bar_data = filtered_df.groupby('Tootekategooria')['Müügisumma'].sum().reset_index().sort_values('Müügisumma', ascending=False)
    fig_bar = px.bar(
        bar_data, x='Tootekategooria', y='Müügisumma',
        title="Müügisumma tootekategooriate kaupa",
        labels={'Tootekategooria': 'Tootekategooria', 'Müügisumma': 'Müügisumma (€)'},
        color='Tootekategooria'
    )
    st.plotly_chart(fig_bar, use_container_width=True)

# Chart 3: Scatter Plot (Profit vs Sales)
# Dynamically check available columns to prevent crash
available_hover = [col for col in ['Piirkond', 'Kliendisegment', 'Kliendi segment', 'Allahindlus'] if col in filtered_df.columns]

fig_scatter = px.scatter(
    filtered_df, x='Müügisumma', y='Kasum', color='Tootekategooria',
    hover_data=available_hover,
    title="Müügisumma vs Kasum igale tehingule",
    labels={'Müügisumma': 'Müügisumma (€)', 'Kasum': 'Kasum (€)', 'Tootekategooria': 'Kategooria'}
)
# Draw zero line for profit/loss division
fig_scatter.add_hline(y=0, line_dash="dash", line_color="red", annotation_text="Kasumi piir")
st.plotly_chart(fig_scatter, use_container_width=True)
