"""
RCA System Dashboard
Root Cause Analysis: FTA + FMEA + Multi-sensor Bayesian RCA
Author: Wassim BELAID
Run: streamlit run dashboard/app.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
from datetime import datetime

from simulation.rca_engine import RCAEngine
from reporting.report_generator import generate_excel_report, generate_pdf_report, get_file_extension

st.set_page_config(page_title="RCA System", page_icon="🔍", layout="wide")
st.markdown("""<style>
.kpi{background:#0d0820;border-radius:10px;padding:14px;border:1px solid #2d1b6e33;text-align:center;margin:4px 0;}
.cause-box{padding:12px;border-radius:0 8px 8px 0;margin:6px 0;border-left:6px solid;}
.immediate{background:#1a0000;border-color:#ff0000;}
.h24{background:#1a0d00;border-color:#ff6600;}
.planned{background:#001a08;border-color:#00cc66;}
.step{background:#0d0820;border-left:3px solid #7b1fa2;padding:6px 10px;
      margin:3px 0;border-radius:0 3px 3px 0;font-size:10.5px;}
.expl{background:#0d0820;border-left:4px solid #7b1fa2;padding:8px 12px;border-radius:0 4px 4px 0;margin:6px 0;}
</style>""", unsafe_allow_html=True)

if "rca_init" not in st.session_state:
    st.session_state.results = None
    st.session_state.engine  = None
    st.session_state.rca_init = True

# SIDEBAR
with st.sidebar:
    st.markdown("## 🔍 RCA System")
    st.caption("IEC 61025 | IEC 60812 | Bayesian RCA")
    st.divider()

    st.subheader("⚙️ Configuration")
    equipment = st.selectbox("Equipment", ["compressor","pump"], format_func=lambda x: x.title())
    fault = st.selectbox("Inject Fault", [
        "bearing_wear","valve_failure","filter_clog","imbalance",
        "misalignment","cooling_failure","overload","normal"
    ], format_func=lambda x: x.replace("_"," ").title())
    n_samples = st.slider("Sensor data points", 80, 300, 150)

    run = st.button("▶ Run Full RCA", use_container_width=True, type="primary")

    st.divider()
    st.subheader("📥 Download Reports")

    if st.session_state.results:
        try:
            excel = generate_excel_report(st.session_state.results)
            st.download_button("📊 Excel Report (7 sheets)", excel,
                file_name=f"rca_report_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True, type="primary")
        except Exception as e:
            st.error(f"Excel: {e}")

        try:
            pdf_content = generate_pdf_report(st.session_state.results)
            ext = get_file_extension(pdf_content)
            st.download_button(f"📄 {'PDF' if ext=='pdf' else 'HTML'} Report",
                pdf_content,
                file_name=f"rca_report_{datetime.now().strftime('%Y%m%d_%H%M')}.{ext}",
                mime="application/pdf" if ext=="pdf" else "text/html",
                use_container_width=True)
        except Exception as e:
            st.error(f"PDF: {e}")
    else:
        st.info("Run analysis to download reports")

    st.divider()
    if st.session_state.results:
        concl = st.session_state.results.get("top_conclusion",{})
        top_c = concl.get("cause","—")
        top_p = concl.get("probability_pct",0)
        urg   = concl.get("urgency","24h")
        col   = {"immediate":"#ff3333","24h":"#ff8c00","planned":"#00cc66"}.get(urg,"#ff8c00")
        st.markdown(f"**🔍 Conclusion:**")
        st.markdown(f'<p style="color:{col};font-weight:bold">{top_c.upper()}</p>', unsafe_allow_html=True)
        st.markdown(f"Confidence: **{top_p:.0f}%** | Urgency: **{urg.upper()}**")

# RUN
if run:
    with st.spinner("Running FTA + FMEA + Sensor Correlation + Bayesian RCA..."):
        engine = RCAEngine(equipment, fault)
        results = engine.run(n_samples=n_samples)
        st.session_state.results = results
        st.session_state.engine  = engine
    st.success(f"✅ RCA complete! Top cause: **{results['root_causes'][0]['cause']}** "
               f"({results['root_causes'][0]['probability_pct']:.0f}% probability)")

# HEADER
st.markdown("## 🔍 Root Cause Analysis System")
st.caption("FTA (IEC 61025) + FMEA (IEC 60812) + Multi-sensor Bayesian RCA | Industrial Equipment")

results = st.session_state.results
if not results:
    st.info("👈 Configure parameters and click **Run Full RCA** to start analysis")
    st.markdown("""
    **This system performs:**
    - 🌳 **FTA** — Fault Tree Analysis (IEC 61025) with minimal cut sets and importance measures
    - 📋 **FMEA** — Failure Mode & Effects Analysis (IEC 60812) with RPN calculation and actions
    - 📡 **Multi-sensor correlation** — Z-score + Isolation Forest + lag analysis
    - 🧮 **Bayesian RCA** — Posterior probability ranking of root cause hypotheses
    - 📥 **Reports** — Excel (7 sheets) + PDF/HTML with step-by-step corrective actions
    """)
    st.stop()

# KPIs
fta    = results.get("fta",{})
fmea_r = results.get("fmea",{})
sensor = results.get("sensor",{})
causes = results.get("root_causes",[])
concl  = results.get("top_conclusion",{})
engine = st.session_state.engine

top_cause  = concl.get("cause","Unknown")
top_prob   = concl.get("probability_pct",0)
urgency    = concl.get("urgency","24h")
urg_color  = {"immediate":"#ff3333","24h":"#ff8c00","planned":"#00cc66"}.get(urgency,"#ff8c00")

# Alert banner
urg_bg = {"immediate":"#1a0000","24h":"#1a0d00","planned":"#001a08"}.get(urgency,"#1a0d00")
st.markdown(f'<div style="background:{urg_bg};border:2px solid {urg_color};border-radius:8px;padding:12px 16px;margin:8px 0">'
    f'<b style="color:{urg_color};font-size:14px">⚠️ ROOT CAUSE: {top_cause.upper()} — {top_prob:.0f}% CONFIDENCE</b><br>'
    f'<span style="color:#aaa">Urgency: {urgency.upper()} | {concl.get("immediate_action","")}</span></div>',
    unsafe_allow_html=True)

# KPI row
k1,k2,k3,k4,k5,k6,k7,k8 = st.columns(8)
summ = fmea_r.get("summary",{})
for col,label,val,color in [
    (k1,"FTA Probability",f"{fta.get('top_event_probability',0):.1e}","#9C27B0"),
    (k2,"Single-Point Fail",fta.get("n_single_point_failures",0),"#ff3333"),
    (k3,"FMEA Critical",summ.get("n_critical",0),"#ff3333"),
    (k4,"FMEA Max RPN",summ.get("max_rpn",0),"#ff8c00"),
    (k5,"Anomalies",sensor.get("n_anomalies",0),"#FFD700"),
    (k6,"ML Anomaly %",f"{sensor.get('ml',{}).get('anomaly_rate_pct',0):.1f}%","#2196F3"),
    (k7,"Hypotheses",len(causes),"#00bcd4"),
    (k8,"Top Confidence",f"{top_prob:.0f}%",urg_color),
]:
    col.markdown(f'<div class="kpi"><p style="color:#aaa;font-size:10px">{label}</p>'
                 f'<h3 style="color:{color};margin:4px 0">{val}</h3></div>', unsafe_allow_html=True)

st.divider()

tab1,tab2,tab3,tab4,tab5 = st.tabs([
    "🌳 FTA","📋 FMEA","📡 Sensors","🧮 Root Causes","⚠️ Actions"
])

# ── TAB 1: FTA ───────────────────────────────────────────────────────────────
with tab1:
    st.subheader("Fault Tree Analysis (FTA) — IEC 61025")
    col_fl, col_fr = st.columns([3,1])

    with col_fl:
        # Tree visualization
        ft_nodes = fta.get("risk_ranking",[])
        if ft_nodes:
            fig_ft = go.Figure()

            # Horizontal bar chart for importance measures
            names = [n["name"][:25] for n in ft_nodes]
            crit  = [n["criticality"] for n in ft_nodes]
            fv    = [n["fussell_vesely"] for n in ft_nodes]
            probs = [n["probability"] for n in ft_nodes]

            fig_ft.add_trace(go.Bar(y=names, x=crit, orientation="h",
                name="Criticality Index", marker_color="#9C27B0",
                text=[f"{v:.5f}" for v in crit], textposition="auto"))
            fig_ft.add_trace(go.Bar(y=names, x=fv, orientation="h",
                name="Fussell-Vesely", marker_color="#2196F3", opacity=0.7,
                text=[f"{v:.4f}" for v in fv], textposition="auto"))

            fig_ft.update_layout(template="plotly_dark", barmode="overlay",
                height=380, margin=dict(l=0,r=0,t=10,b=0),
                title="Importance Measures — Maintenance Priority",
                xaxis_title="Importance Index", legend=dict(orientation="h"))
            st.plotly_chart(fig_ft, use_container_width=True)

        # MCS table
        mcs_data = fta.get("minimal_cut_sets",[])
        if mcs_data:
            mcs_df = pd.DataFrame(mcs_data)
            mcs_df["order_label"] = mcs_df["order"].apply(
                lambda o: f"⚠️ Order {o} — SPOF!" if o==1 else f"Order {o}")
            st.dataframe(mcs_df[["id","order_label","probability","risk_pct","description"]].rename(
                columns={"id":"MCS #","order_label":"Order","probability":"Probability",
                         "risk_pct":"Risk %","description":"Events"}),
                use_container_width=True, hide_index=True, height=200)

    with col_fr:
        top_p = fta.get("top_event_probability",0)
        n_spf = fta.get("n_single_point_failures",0)
        st.markdown(f"""**FTA Results:**
- Top event prob: **{top_p:.3e}**
- Cut sets: **{fta.get("n_minimal_cut_sets",0)}**
- Single-point failures: **{"⚠️ " if n_spf>0 else "✅ "}{n_spf}**

**Importance Measures:**

| Measure | Meaning |
|---------|---------|
| Criticality | Best for PM priority |
| Fussell-Vesely | Risk contribution |
| Birnbaum | Sensitivity |

**Single-point failures (order-1 MCS)** are the most critical — one failure alone causes system shutdown. Eliminate by adding redundancy.
        """)

    # Explanation
    with st.expander("📚 FTA Theory & How to Use Results"):
        st.markdown("""
**Fault Tree Analysis (IEC 61025)** is a **deductive, top-down** method:
1. Start from the top event (system failure)
2. Identify immediate causes connected by Boolean gates (AND/OR)
3. Continue until reaching basic events (component failures)

**Minimal Cut Sets (MCS):**
- Smallest combination of basic events sufficient to cause the top event
- Order-1 MCS = Single Point of Failure (SPOF) → **highest priority to eliminate**
- Order-2 = 2 simultaneous failures required → less critical

**Importance Measures tell you WHERE to invest in reliability:**
- **Criticality** = I_Birnbaum × p_i / P_top → best overall ranking for PM schedule
- **Fussell-Vesely** = % of failures contributed by this event → focus on highest FV first
- **Birnbaum** = how much reliability improves if component is perfect → justify redundancy
        """)

# ── TAB 2: FMEA ──────────────────────────────────────────────────────────────
with tab2:
    st.subheader("FMEA — Failure Mode and Effects Analysis (IEC 60812)")
    summ = fmea_r.get("summary",{})
    c1,c2,c3,c4,c5 = st.columns(5)
    c1.metric("Total Modes", summ.get("n_failure_modes",0))
    c2.metric("CRITICAL ≥200", summ.get("n_critical",0), delta="-target 0")
    c3.metric("HIGH ≥125", summ.get("n_high",0))
    c4.metric("Max RPN", summ.get("max_rpn",0))
    c5.metric("Pareto: top modes → 80% risk",
              f"{summ.get('pareto_pct',0):.0f}%")

    col_f1, col_f2 = st.columns([2,1])
    with col_f1:
        fm_data = fmea_r.get("all_failure_modes",[])
        if fm_data:
            fm_df = pd.DataFrame(fm_data)
            fig_fmea = go.Figure()
            risk_colors = {"CRITICAL":"#ff3333","HIGH":"#ff8c00","MEDIUM":"#ffcc00","LOW":"#00cc66"}
            for risk, color in risk_colors.items():
                mask = fm_df["risk_level"] == risk
                if mask.any():
                    sub = fm_df[mask]
                    fig_fmea.add_trace(go.Bar(
                        x=sub["component"], y=sub["RPN"],
                        name=f"{risk} (RPN)",
                        marker_color=color,
                        text=sub["RPN"], textposition="auto",
                    ))
            fig_fmea.add_hline(y=200, line_dash="dash", line_color="red", annotation_text="CRITICAL ≥200")
            fig_fmea.add_hline(y=125, line_dash="dash", line_color="orange", annotation_text="HIGH ≥125")
            fig_fmea.update_layout(template="plotly_dark", height=320, barmode="group",
                margin=dict(l=0,r=0,t=10,b=0), yaxis_title="RPN", title="FMEA Risk Priority Numbers")
            st.plotly_chart(fig_fmea, use_container_width=True)

    with col_f2:
        comp_risk = fmea_r.get("component_risk",[])
        if comp_risk:
            cr_df = pd.DataFrame(comp_risk)
            fig_cr = px.pie(cr_df, names="component", values="rpn_sum",
                title="Risk by Component", hole=0.35)
            fig_cr.update_layout(template="plotly_dark", height=280, margin=dict(l=0,r=0,t=30,b=0))
            st.plotly_chart(fig_cr, use_container_width=True)

    # Full FMEA table
    if fm_data:
        display_cols = ["component","failure_mode","failure_cause","S","O","D","RPN","risk_level","action","responsible"]
        avail = [c for c in display_cols if c in fm_df.columns]
        styled_df = fm_df[avail].copy()
        st.dataframe(styled_df, use_container_width=True, hide_index=True, height=300)

# ── TAB 3: SENSORS ───────────────────────────────────────────────────────────
with tab3:
    st.subheader("Multi-Sensor Analysis — Anomaly Detection & Correlation")
    c1,c2,c3 = st.columns(3)
    c1.metric("Sensors", sensor.get("n_sensors",0))
    c2.metric("Anomalies detected", sensor.get("n_anomalies",0))
    c3.metric("ML anomaly rate", f"{sensor.get('ml',{}).get('anomaly_rate_pct',0):.1f}%")

    if engine and engine.sensor_df is not None:
        df = engine.sensor_df
        col_s1, col_s2 = st.columns([2,1])

        with col_s1:
            # Time series plot
            fig_ts = go.Figure()
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            colors_ts = px.colors.qualitative.Plotly

            for i, col in enumerate(numeric_cols[:6]):
                fig_ts.add_trace(go.Scatter(
                    x=list(range(len(df))), y=df[col].values,
                    mode="lines", name=col[:20],
                    line=dict(color=colors_ts[i % len(colors_ts)], width=1.5)
                ))
                # Mark anomalies
                if engine.anomalies:
                    for an in engine.anomalies:
                        if an.sensor_id == col:
                            fig_ts.add_vline(x=int(len(df)*0.7), line_dash="dot",
                                line_color="red", opacity=0.5)

            # Fault injection line
            fig_ts.add_vline(x=int(len(df)*0.6), line_dash="dash",
                line_color="yellow", annotation_text="Fault start")
            fig_ts.update_layout(template="plotly_dark", height=360,
                margin=dict(l=0,r=0,t=10,b=0), title="Sensor Time Series",
                xaxis_title="Sample", yaxis_title="Normalized value")
            st.plotly_chart(fig_ts, use_container_width=True)

        with col_s2:
            # Correlation heatmap
            if len(numeric_cols) > 2:
                corr_matrix = df[numeric_cols].corr()
                fig_hm = go.Figure(go.Heatmap(
                    z=corr_matrix.values,
                    x=[c[:12] for c in corr_matrix.columns],
                    y=[c[:12] for c in corr_matrix.index],
                    colorscale="RdBu", zmid=0,
                    text=[[f"{v:.2f}" for v in row] for row in corr_matrix.values],
                    texttemplate="%{text}", textfont_size=8,
                ))
                fig_hm.update_layout(template="plotly_dark", height=360,
                    margin=dict(l=0,r=0,t=10,b=0), title="Correlation Matrix")
                st.plotly_chart(fig_hm, use_container_width=True)

    # Anomalies
    if sensor.get("anomalies"):
        st.subheader("Detected Anomalies")
        an_df = pd.DataFrame(sensor["anomalies"])
        st.dataframe(an_df, use_container_width=True, hide_index=True)

    # Top correlations
    if sensor.get("top_correlations"):
        st.subheader("Top Sensor Correlations (Cause-Effect Analysis)")
        for corr in sensor["top_correlations"][:5]:
            r = corr.get("pearson_r",0)
            strength_color = "#ff3333" if abs(r)>0.8 else ("#ff8c00" if abs(r)>0.6 else "#aaa")
            st.markdown(f'<div style="background:#0d1a2e;border-left:3px solid {strength_color};'
                f'padding:6px 10px;margin:3px 0;border-radius:0 4px 4px 0">'
                f'<b>{corr["sensor_a"]} ↔ {corr["sensor_b"]}</b> | r={r:.4f} | '
                f'{corr["interpretation"]} | {corr["cause_effect"]}</div>',
                unsafe_allow_html=True)

# ── TAB 4: ROOT CAUSES ───────────────────────────────────────────────────────
with tab4:
    st.subheader("Root Cause Ranking — Bayesian Inference")

    col_rc1, col_rc2 = st.columns([2,1])
    with col_rc1:
        if causes:
            fig_rc = go.Figure()
            cause_names = [c["cause"][:25] for c in causes]
            probs = [c["probability_pct"] for c in causes]
            conf_colors = {"high":"#ff3333","medium":"#ff8c00","low":"#aaa"}
            bar_colors = [conf_colors.get(c.get("confidence","low"),"#aaa") for c in causes]

            fig_rc.add_trace(go.Bar(
                x=probs, y=cause_names, orientation="h",
                marker_color=bar_colors,
                text=[f"{p:.1f}%" for p in probs],
                textposition="auto",
            ))
            fig_rc.update_layout(template="plotly_dark", height=320,
                margin=dict(l=0,r=0,t=10,b=0),
                xaxis_title="Posterior Probability (%)",
                title="Bayesian Root Cause Ranking")
            st.plotly_chart(fig_rc, use_container_width=True)

    with col_rc2:
        st.markdown("""**Bayesian Formula:**""")
        st.code("P(cause|evidence) ∝\n  P(evidence|cause) × P(cause)")
        st.markdown("""
**Legend:**
- 🔴 HIGH confidence (>40%)
- 🟠 MEDIUM confidence (>20%)
- ⚫ LOW confidence (<20%)

**Evidence sources:**
- Sensor Z-scores > 2σ
- ML anomaly patterns
- Correlation lags
- Failure mode priors
        """)

    # Hypothesis details
    for cause in causes:
        prob = cause.get("probability_pct",0)
        conf = cause.get("confidence","low")
        urg  = cause.get("urgency","24h")
        urg_css = "immediate" if urg=="immediate" else ("h24" if urg=="24h" else "planned")
        icon = {"immediate":"🔴","24h":"🟠","planned":"🟢"}.get(urg,"⚪")

        with st.expander(f"{icon} #{cause.get('rank',0)} — {cause.get('cause','')} ({prob:.1f}% | {conf.upper()} confidence)"):
            c1,c2 = st.columns([2,1])
            with c1:
                st.markdown("**Supporting Evidence:**")
                for ev in cause.get("evidence",[]):
                    st.markdown(f"• {ev}")
                st.markdown(f"**Action:** {cause.get('action','')}")
            with c2:
                st.metric("Probability", f"{prob:.1f}%")
                st.metric("Urgency", urg.upper())
                st.metric("Reference", cause.get("iso_ref","—"))

# ── TAB 5: ACTIONS ───────────────────────────────────────────────────────────
with tab5:
    st.subheader("⚠️ Corrective Action Plan — ISO 9001:2015 Clause 10.2")
    st.caption("All actions must be recorded in CMMS with completion date and before/after measurements.")

    n_imm = sum(1 for c in causes if c.get("urgency")=="immediate")
    n_24h = sum(1 for c in causes if c.get("urgency")=="24h")
    c1,c2,c3 = st.columns(3)
    c1.metric("🔴 Immediate", n_imm)
    c2.metric("🟠 Within 24h", n_24h)
    c3.metric("🟢 Planned", len(causes)-n_imm-n_24h)

    for cause in causes:
        urg = cause.get("urgency","24h")
        urg_css = "immediate" if urg=="immediate" else ("h24" if urg=="24h" else "planned")
        icon = {"immediate":"🔴","24h":"🟠","planned":"🟢"}.get(urg,"⚪")
        steps = cause.get("steps",[])
        prob = cause.get("probability_pct",0)

        st.markdown(
            f'<div class="cause-box {urg_css}">'
            f'<b style="font-size:13px">{icon} [{urg.upper()}] #{cause.get("rank",0)} — '
            f'{cause.get("cause","")} ({prob:.0f}% probability)</b><br>'
            f'<i style="color:#aaa">{cause.get("action","")[:120]}</i>'
            f'</div>', unsafe_allow_html=True)

        for step in steps:
            st.markdown(f'<div class="step">{step}</div>', unsafe_allow_html=True)

        st.markdown(f"📋 **Reference:** {cause.get('iso_ref','ISO 9001')} | "
                    f"🔍 **Verify:** Re-measure sensors after action to confirm resolution")
        st.divider()

    # FMEA top actions
    st.subheader("FMEA Critical Actions (RPN ≥ 125)")
    top_fms = fmea_r.get("top_failure_modes",[])
    for fm in top_fms[:6]:
        rpn = fm.get("RPN",0)
        if rpn >= 125:
            risk = fm.get("risk_level","MEDIUM")
            rc = {"CRITICAL":"#ff3333","HIGH":"#ff8c00","MEDIUM":"#ffcc00"}.get(risk,"#aaa")
            st.markdown(
                f'<div style="background:#0d1a2e;border-left:5px solid {rc};'
                f'padding:10px;border-radius:0 6px 6px 0;margin:5px 0">'
                f'<b style="color:{rc}">[RPN={rpn}] {fm.get("component","")} — {fm.get("failure_mode","")}</b><br>'
                f'🔧 {fm.get("recommended_action","")} | '
                f'👤 {fm.get("responsible","")} | ⏰ Target: {fm.get("target_date","30 days") if isinstance(fm.get("target_date",""),str) else "30 days"}'
                f'</div>', unsafe_allow_html=True)
