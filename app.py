import streamlit as st
import pandas as pd
import plotly.express as px
import os
import time

# Seadistame lehe pealkirja ja paigutuse
st.set_page_config(page_title="Müügianalüüsi Paneel", layout="wide")

st.title("📊 Ettevõtte Müügitulemuste ja Kasumlikkuse Seirepaneel")
st.markdown("Antud paneel võimaldab interaktiivselt uurida müügitulemusi, filtreerida andmeid ning seadistada jooksvat värskendamist.")

# Funktsioon andmete lugemiseks ja ettevalmistamiseks
@st.cache_data(ttl=5) # Cache aegub kiiresti, et toetada andmeallika muudatuste märkamist
def laadi_andmed(failitee="muugiandmed_capstone.csv"):
    if not os.path.exists(failitee):
        return None
    andmed = pd.read_csv(failitee, encoding="utf-8-sig")
    andmed["Kuupäev"] = pd.to_datetime(andmed["Kuupäev"])
    return andmed

df = laadi_andmed()

if df is None:
    st.error("Viga: Andmefaili 'muugiandmed_capstone.csv' ei leitud! Palun veenduge, et fail on rakendusega samas kaustas.")
else:
    # --- Külgriba Filtrid ---
    st.sidebar.header("Andmete filtreerimine")
    
    # Jooksev värskendamine
    st.sidebar.subheader("🔄 Andmete värskendamine")
    automaatne_varskendus = st.sidebar.checkbox("Aktiveeri jooksev värskendamine (iga 10s)")
    
    # Kuupäeva filter
    min_kuupaev = df["Kuupäev"].min().to_pydatetime()
    max_kuupaev = df["Kuupäev"].max().to_pydatetime()
    
    valitud_vahemik = st.sidebar.date_input(
        "Vali periood",
        value=(min_kuupaev, max_kuupaev),
        min_value=min_kuupaev,
        max_value=max_kuupaev
    )
    
    # Piirkonna filter
    koik_piirkonnad = sorted(df["Piirkond"].unique())
    valitud_piirkonnad = st.sidebar.multiselect("Piirkond / Turg", options=koik_piirkonnad, default=koik_piirkonnad)
    
    # Tootekategooria filter
    koik_kategooriad = sorted(df["Tootekategooria"].unique())
    valitud_kategooriad = st.sidebar.multiselect("Tootekategooria", options=koik_kategooriad, default=koik_kategooriad)
    
    # Kliendisegmendi filter
    koik_segmendid = sorted(df["Kliendisegment"].unique())
    valitud_segmendid = st.sidebar.multiselect("Kliendisegment", options=koik_segmendid, default=koik_segmendid)
    
    # --- Andmete Filtreerimine ---
    filtreeritud_df = df[
        (df["Piirkond"].isin(valitud_piirkonnad)) &
        (df["Tootekategooria"].isin(valitud_kategooriad)) &
        (df["Kliendisegment"].isin(valitud_segmendid))
    ]
    
    if isinstance(valitud_vahemik, tuple) and len(valitud_vahemik) == 2:
        algus, lopp = pd.to_datetime(valitud_vahemik[0]), pd.to_datetime(valitud_vahemik[1])
        filtreeritud_df = filtreeritud_df[
            (filtreeritud_df["Kuupäev"] >= algus) & (filtreeritud_df["Kuupäev"] <= lopp)
        ]
        
    # --- Põhinäitajate (KPI) Arvutamine ---
    if not filtreeritud_df.empty:
        kogumyyk = filtreeritud_df["Müügisumma"].sum()
        kogukasum = filtreeritud_df["Kasum"].sum()
        keskmine_allahindlus = filtreeritud_df["Allahindlus"].mean() * 100
        tehingute_arv = len(filtreeritud_df)
        kasumimarginaal = (kogukasum / kogumyyk * 100) if kogumyyk != 0 else 0
    else:
        kogumyyk = kogukasum = keskmine_allahindlus = tehingute_arv = kasumimarginaal = 0
        
    # --- KPI plokkide kuvamine ---
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    kpi1.metric("Kogumüük", f"{kogumyyk:,.2f} rahaühikut".replace(",", " "))
    
    # Kasumivärv: negatiivne kasum punaseks, positiivne roheliseks
    if kogukasum < 0:
        kpi2.metric("Kogukasum (Kahjum)", f"{kogukasum:,.2f} rahaühikut".replace(",", " "), delta=f"{kasumimarginaal:.1f}% marginaal", delta_color="inverse")
    else:
        kpi2.metric("Kogukasum", f"{kogukasum:,.2f} rahaühikut".replace(",", " "), delta=f"{kasumimarginaal:.1f}% marginaal")
        
    kpi3.metric("Keskmine Allahindlus", f"{keskmine_allahindlus:.1f}%")
    kpi4.metric("Tehingute arv", f"{tehingute_arv} tk")
    
    st.markdown("---")
    
    # --- Interaktiivsed Graafikud ---
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📈 Müügi ja kasumi dünaamika ajas")
        if not filtreeritud_df.empty:
            grupeeritud_aeg = filtreeritud_df.groupby(df["Kuupäev"].dt.to_period("M")).agg({
                "Müügisumma": "sum",
                "Kasum": "sum"
            }).to_timestamp().reset_index()
            
            fig_trend = px.line(
                grupeeritud_aeg, 
                x="Kuupäev", 
                y=["Müügisumma", "Kasum"], 
                labels={"value": "Rahaühikut", "Kuupäev": "Aeg", "variable": "Näitaja"},
                title="Müük ja kasum kuude lõikes",
                color_discrete_sequence=["#1f77b4", "#ff7f0e"]
            )
            st.plotly_chart(fig_trend, use_container_width=True)
        else:
            st.info("Valitud filtritega andmeid ei leitud graafiku kuvamiseks.")
            
    with col2:
        st.subheader("🛍️ Müük tootekategooriate ja piirkondade lõikes")
        if not filtreeritud_df.empty:
            fig_kat = px.bar(
                filtreeritud_df, 
                x="Tootekategooria", 
                y="Müügisumma", 
                color="Piirkond",
                labels={"Müügisumma": "Müügisumma (rahaühikut)"},
                barmode="group",
                title="Müügimaht kategooriate ja turgude kaupa"
            )
            st.plotly_chart(fig_kat, use_container_width=True)
        else:
            st.info("Valitud filtritega andmeid ei leitud graafiku kuvamiseks.")
            
    # --- Jooksev värskendus loogika ---
    if automaatne_varskendus:
        time.sleep(10)
        st.rerun()
