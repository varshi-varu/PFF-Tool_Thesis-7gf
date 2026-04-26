import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import io
import json

# ── Engine import ──────────────────────────────────────────────────────────────
try:
    from pfff_engine import (
        PROJECTS, MODES, HURDLES, C,
        compute_scn, run_mcs, simulate_mode,
        spearman_tornado, rcf_acid_test, eirr_iter,
        fi_color, verdict,
    )
except ImportError as e:
    st.error("Cannot import pfff_engine.py — ensure it is in the same folder.")
    st.stop()

# ── Page config & CSS ──────────────────────────────────────────────────────────
st.set_page_config(page_title="PFFF v11 — NHAI DPR Auditor", page_icon="🏛️", layout="wide")

# CSS to fix top cut-off and make metrics large and professional
st.markdown("""
<style>
    .block-container {padding-top: 3.5rem;}
    .big-metric {background:#f8f9fa; border-radius:10px; padding:25px; border-left:10px solid; text-align:center;}
    .big-metric-val {font-size:3.5rem; font-weight:800; margin:0;}
    .big-metric-lbl {font-size:1.1rem; color:#6c757d; font-weight:600;}
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🏛️ Project Parameters")
    tmpl = st.selectbox("Load DPR Template", list(PROJECTS.keys()), format_func=lambda c: PROJECTS[c]["name"])
    
    if st.button("📂 Load Data", use_container_width=True):
        st.session_state["loaded_p"] = dict(PROJECTS[tmpl])
        st.session_state["results"] = None # Clear old results

    if "loaded_p" not in st.session_state:
        st.session_state["loaded_p"] = dict(PROJECTS["P2"])
    
    p = st.session_state["loaded_p"]
    
    st.divider()
    zero_stress = st.toggle("🟢 Zero-Stress Proof", help="Forces perfect DPR conditions for mathematical proof.")
    run_btn = st.button("🚀 RUN FORENSIC AUDIT", type="primary", use_container_width=True)
    st.divider()
    
    with st.expander("📝 Project Identity", expanded=True):
        p["name"] = st.text_input("Name", p["name"])
        p["dpr_mode"] = st.selectbox("Simulate Mode", MODES, index=MODES.index(p.get("dpr_mode","EPC")))
    
    with st.expander("🏗️ SCN Site Readiness", expanded=True):
        p["la_pct"] = st.slider("LA% Complete", 0, 100, int(p.get("la_pct",50)))
        p["geotech"] = st.select_slider("Geotech Quality", ["DESKTOP","PARTIAL","COMPLETE"], value=p.get("geotech","PARTIAL"))
        p["contractor"] = st.select_slider("Contractor Status", ["STRESSED","ADEQUATE","STRONG"], value=p.get("contractor","ADEQUATE"))

# ── Global Simulation Logic (Above Tabs to prevent NameError) ─────────────────
if run_btn:
    with st.spinner("Simulating 10,000 project outcomes..."):
        # Zero-Stress Override Logic
        if zero_stress:
            scn = compute_scn(p)
            scn.update({"v05_mean_mult": 1.0, "v05_sigma": 0.001, "v07_ps": 0.0, "muA": p["yr1_aadt"], "sA": 0.001, "w2": 0.0})
        else:
            scn = compute_scn(p)
            
        samp = run_mcs(p, scn, 10000)
        res = simulate_mode(p, scn, samp, p["dpr_mode"], 10000)
        torn = spearman_tornado(p, scn, samp, res["eirr_arr"])
        rcf = rcf_acid_test(p, scn, samp, res["fi_p"])
        
        st.session_state["results"] = {"res": res, "scn": scn, "samp": samp, "torn": torn, "rcf": rcf}

# ── Main UI ───────────────────────────────────────────────────────────────────
tab0, tab1, tab2, tab3 = st.tabs(["🏠 OVERVIEW", "📊 DASHBOARD", "🔬 INSIGHTS", "📋 DATA AUDIT"])

with tab0:
    st.title("PFFF v11.0: Forensic Decision Support")
    st.markdown("""
    ### Probabilistic Feasibility Fragility Framework
    This tool stress-tests **NHAI DPRs** by simulating 10,000 "parallel project universes".
    
    **Instructions:**
    1. Select a project template from the sidebar.
    2. Adjust the **SCN Risk Sliders** to reflect actual site conditions (e.g., lower LA%).
    3. Click **Run Forensic Audit** to see the true probability of success.
    """)
    st.info("👈 Use the controls on the left to initialize and run the audit.")

# Display results only if they exist in session state
if "results" in st.session_state and st.session_state["results"] is not None:
    data = st.session_state["results"]
    res, scn, samp, torn, rcf = data["res"], data["scn"], data["samp"], data["torn"], data["rcf"]
    fi = res["fi_p"]

    with tab1:
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(f"<div class='big-metric' style='border-left-color:{fi_color(fi)[1]}'><p class='big-metric-lbl'>PRIMARY FRAGILITY</p><p class='big-metric-val' style='color:{fi_color(fi)[1]}'>{fi:.1f}%</p><p>{verdict(fi)}</p></div>", unsafe_allow_html=True)
        with c2:
            st.markdown(f"<div class='big-metric' style='border-left-color:#0D6EFD'><p class='big-metric-lbl'>SIMULATED P50 EIRR</p><p class='big-metric-val'>{np.percentile(res['eirr_arr']*100, 50):.2f}%</p><p>Hurdle: 12.0%</p></div>", unsafe_allow_html=True)
        with c3:
            st.markdown(f"<div class='big-metric' style='border-left-color:#6c757d'><p class='big-metric-lbl'>DPR STATED EIRR</p><p class='big-metric-val'>{p['dpr_eirr']:.2f}%</p><p>Consultant 'Inside View'</p></div>", unsafe_allow_html=True)

        if zero_stress:
            st.success("✅ **Zero-Stress Proof Active:** Distribution is locked to DPR assumptions for mathematical validation.")

        st.divider()
        st.subheader("Outcome Histograms (10,000 Iterations)")
        # ... (Insert histogram code here using 'res') ...

    with tab2:
        st.subheader("Stage 2 — RCF Acid Test (Forensic Response)")
        if rcf:
            st.error(f"**Verdict:** {rcf['decision']} | RCF-Adjusted EIRR: {rcf['rcf_eirr']:.2f}%")
        else:
            st.success("Project is Green. No Stage 2 adjustment needed.")
        
        st.divider()
        st.subheader("Fragility Driver Tornado")
        # ... (Insert Tornado chart using 'torn') ...

    with tab3:
        st.subheader("Raw SCN Logic Weights")
        st.json(scn)

else:
    with tab1: st.warning("Please click 'RUN FORENSIC AUDIT' in the sidebar to generate the dashboard.")