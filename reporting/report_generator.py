"""
RCA Report Generator — Excel (7 sheets) + PDF
Detailed Root Cause Analysis reports with step-by-step action plans

Sheets:
1. Executive Summary   — RCA conclusion + traffic light
2. FTA Results         — Fault tree, cut sets, importance measures
3. FMEA Table          — Full FMEA with RPN before/after
4. Sensor Anomalies    — Detected anomalies + probable causes
5. Root Cause Ranking  — Bayesian hypotheses with probabilities
6. Corrective Actions  — Prioritized step-by-step action plan
7. Standards & Audit   — ISO references + traceability log

Author: Wassim BELAID
"""

import io
import numpy as np
import pandas as pd
from datetime import datetime
from typing import Dict, List, Optional


# ── Severity colour helpers ──────────────────────────────────────────────────
SEV_COLORS = {
    "CRITICAL": "#ffcdd2", "HIGH": "#fff9c4",
    "MEDIUM": "#fff3e0",   "LOW": "#e8f5e9",
    "critical": "#ffcdd2", "high": "#fff9c4",
    "medium": "#fff3e0",   "low": "#e8f5e9",
    "warning": "#fff9c4",  "alarm": "#ffe0b2",
    "immediate": "#ffcdd2","24h": "#fff9c4", "planned": "#e8f5e9",
    "good": "#e8f5e9",     "warn": "#fff9c4",
}
SEV_FONT = {
    "CRITICAL": "#b71c1c", "HIGH": "#f57f17",
    "MEDIUM": "#e65100",   "LOW": "#1b5e20",
    "critical": "#b71c1c", "high": "#f57f17",
    "medium": "#e65100",   "low": "#1b5e20",
    "warning": "#f57f17",  "alarm": "#e65100",
    "immediate": "#b71c1c","24h": "#f57f17",  "planned": "#1b5e20",
    "good": "#1b5e20",     "warn": "#f57f17",
}


def generate_excel_report(rca_results: Dict) -> bytes:
    """
    Generate comprehensive RCA Excel report — 7 sheets.
    """
    output = io.BytesIO()

    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        wb = writer.book

        # ── Global format factory ─────────────────────────────────────────
        def F(**kw):
            return wb.add_format({**kw, "font_name": kw.get("font_name", "Arial")})

        title_f  = F(bold=True, font_size=16, font_color="#1a0a3d")
        sub_f    = F(bold=True, font_size=11, font_color="#1a0a3d")
        hdr_f    = F(bold=True, bg_color="#1a0a3d", font_color="white",
                     border=1, align="center", valign="vcenter", text_wrap=True)
        hdr_red  = F(bold=True, bg_color="#b71c1c", font_color="white",
                     border=1, align="center", valign="vcenter")
        hdr_grn  = F(bold=True, bg_color="#1b5e20", font_color="white",
                     border=1, align="center", valign="vcenter")
        hdr_org  = F(bold=True, bg_color="#e65100", font_color="white",
                     border=1, align="center", valign="vcenter")

        def sev_fmt(level):
            return F(bg_color=SEV_COLORS.get(level,"#fff"),
                     font_color=SEV_FONT.get(level,"#222"),
                     border=1, bold=True, align="center")

        norm_f   = F(border=1, font_size=10)
        bold_f   = F(border=1, bold=True)
        num_f    = F(border=1, num_format="#,##0.0000")
        pct_f    = F(border=1, num_format="0.00%")
        wrap_f   = F(border=1, text_wrap=True, valign="top", font_size=10)
        step_f   = F(border=1, text_wrap=True, valign="top", font_size=10,
                     bg_color="#f5f5f5", font_color="#1a0a3d")
        italic_f = F(border=1, italic=True, font_color="#555", font_size=9)
        ref_f    = F(border=1, italic=True, font_color="#1a0a3d", font_size=9)
        code_f   = F(bg_color="#ede7f6", border=1, font_name="Courier New",
                     font_size=10, font_color="#1a0a3d")

        fta    = rca_results.get("fta", {})
        fmea   = rca_results.get("fmea", {})
        sensor = rca_results.get("sensor", {})
        causes = rca_results.get("root_causes", [])
        concl  = rca_results.get("top_conclusion", {})
        equip  = rca_results.get("equipment", "compressor")
        fault  = rca_results.get("fault_injected", "unknown")
        now    = rca_results.get("run_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

        # ══════════════════════════════════════════════════════════════════
        # SHEET 1 — EXECUTIVE SUMMARY
        # ══════════════════════════════════════════════════════════════════
        ws1 = wb.add_worksheet("1-Executive Summary")
        writer.sheets["1-Executive Summary"] = ws1
        ws1.set_column("A:A", 35); ws1.set_column("B:D", 25)
        ws1.set_row(0, 38)

        ws1.write("A1", "ROOT CAUSE ANALYSIS (RCA) — Executive Report", title_f)
        ws1.write("A2", f"Equipment: {equip.upper()} | Fault: {fault.replace('_',' ').title()} | {now}")
        ws1.write("A3", "Wassim BELAID | IEC 61025 (FTA) | IEC 60812 (FMEA) | ISO 9001:2015")

        # Top conclusion banner
        top_cause = concl.get("cause","Unknown")
        top_prob  = concl.get("probability_pct", 0)
        urgency   = concl.get("urgency","24h")
        row = 5
        ws1.merge_range(f"A{row}:D{row}",
            f"⚠️ ROOT CAUSE IDENTIFIED: {top_cause.upper()} — Confidence {top_prob:.0f}%",
            F(bold=True, bg_color=SEV_COLORS.get(urgency,"#fff9c4"),
              font_color=SEV_FONT.get(urgency,"#f57f17"),
              border=2, font_size=13, align="center"))
        row += 1
        ws1.merge_range(f"A{row}:D{row}",
            f"URGENCY: {urgency.upper()} | Immediate action: {concl.get('immediate_action','')}",
            F(bold=True, bg_color="#1a0a3d", font_color="white",
              border=1, font_size=11, align="center"))
        row += 2

        # KPI summary
        ws1.merge_range(f"A{row}:D{row}", "RCA ANALYSIS SUMMARY", hdr_f); row += 1
        summary_items = [
            ("Equipment",             equip.title()),
            ("Fault injected (test)", fault.replace("_"," ").title()),
            ("FTA — Top Event Prob.", f"{fta.get('top_event_probability',0):.2e}"),
            ("FTA — Single Point Failures", str(fta.get("n_single_point_failures",0))),
            ("FTA — Minimal Cut Sets", str(fta.get("n_minimal_cut_sets",0))),
            ("FMEA — Failure Modes", str(fmea.get("summary",{}).get("n_failure_modes",0))),
            ("FMEA — CRITICAL (RPN≥200)", str(fmea.get("summary",{}).get("n_critical",0))),
            ("FMEA — HIGH (RPN≥125)",     str(fmea.get("summary",{}).get("n_high",0))),
            ("Sensors Monitored",     str(sensor.get("n_sensors",0))),
            ("Anomalies Detected",    str(sensor.get("n_anomalies",0))),
            ("ML Anomaly Rate",       f"{sensor.get('ml',{}).get('anomaly_rate_pct',0):.1f}%"),
            ("Root Cause (Top)",      top_cause),
            ("Confidence",            causes[0].get("confidence","—").upper() if causes else "—"),
        ]
        ws1.write(row, 0, "Parameter", hdr_f); ws1.write(row, 1, "Value", hdr_f)
        ws1.write(row, 2, "Assessment", hdr_f); row += 1

        for label, val in summary_items:
            ws1.write(row, 0, label, bold_f)
            ws1.write(row, 1, val, bold_f)
            if "Critical" in label or "Single Point" in label:
                n = int(val) if val.isdigit() else 0
                ws1.write(row, 2, "⚠️ Requires immediate action" if n>0 else "✅ OK",
                          sev_fmt("critical" if n>0 else "low"))
            else:
                ws1.write(row, 2, "—", norm_f)
            row += 1

        # Corrective steps for top cause
        row += 1
        ws1.merge_range(f"A{row}:D{row}", "IMMEDIATE ACTION PLAN (Top Root Cause)", hdr_red); row += 1
        steps = concl.get("steps", [])
        for i, step in enumerate(steps):
            ws1.write(row, 0, f"Step {i+1}", bold_f)
            ws1.merge_range(row, 1, row, 3, step, step_f)
            ws1.set_row(row, 35); row += 1

        # ══════════════════════════════════════════════════════════════════
        # SHEET 2 — FTA RESULTS
        # ══════════════════════════════════════════════════════════════════
        ws2 = wb.add_worksheet("2-FTA Results")
        writer.sheets["2-FTA Results"] = ws2
        ws2.set_column("A:A", 30); ws2.set_column("B:E", 22)
        ws2.write("A1", "FAULT TREE ANALYSIS (FTA) — IEC 61025", title_f)
        ws2.merge_range("A2:E2",
            "Deductive top-down analysis. Each minimal cut set (MCS) is a sufficient "
            "combination of basic failures to cause the top event (system shutdown).", italic_f)

        # Summary
        row = 4
        ws2.merge_range(f"A{row}:E{row}", "FTA QUANTITATIVE RESULTS", hdr_f); row += 1
        ws2.write(row,0,"Top Event",hdr_f); ws2.write(row,1,"Probability",hdr_f)
        ws2.write(row,2,"MCS Total",hdr_f); ws2.write(row,3,"Single-Point",hdr_f)
        ws2.write(row,4,"Risk Level",hdr_f); row += 1
        top_p = fta.get("top_event_probability",0)
        n_spf = fta.get("n_single_point_failures",0)
        ws2.write(row,0,fta.get("top_event_name",""),bold_f)
        ws2.write(row,1,f"{top_p:.2e}",bold_f)
        ws2.write(row,2,fta.get("n_minimal_cut_sets",0),bold_f)
        ws2.write(row,3,n_spf,sev_fmt("critical") if n_spf>0 else sev_fmt("low"))
        ws2.write(row,4,"HIGH" if top_p>0.01 else "MEDIUM" if top_p>0.001 else "LOW",
                  sev_fmt("high" if top_p>0.01 else "medium" if top_p>0.001 else "low")); row += 2

        # Explanation box
        ws2.merge_range(f"A{row}:E{row}", "HOW TO READ THIS ANALYSIS", hdr_grn); row += 1
        explanations = [
            ("Minimal Cut Set (MCS)",
             "Smallest combination of basic events that causes system failure. "
             "Order-1 MCS = single point of failure (SPOF) — most critical, eliminate first. "
             "Order-2 = 2 simultaneous failures required — less critical but monitor."),
            ("Fussell-Vesely Importance",
             "Fraction of system failure probability contributed by this event. "
             "I_FV = 1.0 means this single event accounts for 100% of failures. "
             "Prioritize maintenance on events with highest Fussell-Vesely index."),
            ("Birnbaum Importance",
             "How much system reliability improves if this component becomes perfectly reliable. "
             "High Birnbaum = component is critical path. "
             "Use to justify investment in better components or redundancy."),
            ("Criticality Importance",
             "Combines probability × Birnbaum. Best indicator for maintenance prioritization. "
             "I_CR = I_Birnbaum × p_i / P_top. Rank components by criticality for inspection schedule."),
        ]
        ws2.write(row,0,"Concept",hdr_grn); ws2.write(row,1,"Explanation",hdr_grn)
        ws2.merge_range(row,1,row,4,"",hdr_grn); row += 1
        for concept, expl in explanations:
            ws2.write(row,0,concept,bold_f)
            ws2.merge_range(row,1,row,4,expl,wrap_f); ws2.set_row(row,45); row += 1

        # MCS Table
        row += 1
        ws2.merge_range(f"A{row}:E{row}", "MINIMAL CUT SETS — Priority List", hdr_f); row += 1
        ws2.write(row,0,"MCS #",hdr_f); ws2.write(row,1,"Order",hdr_f)
        ws2.write(row,2,"Probability",hdr_f); ws2.write(row,3,"Risk Contribution (%)",hdr_f)
        ws2.write(row,4,"Description",hdr_f); row += 1

        for mcs in fta.get("minimal_cut_sets",[]):
            sev = "critical" if mcs["order"]==1 else ("high" if mcs["order"]==2 else "medium")
            ws2.write(row,0,mcs["id"],norm_f)
            ws2.write(row,1,f"Order {mcs['order']}",sev_fmt(sev))
            ws2.write(row,2,f"{mcs['probability']:.2e}",norm_f)
            ws2.write(row,3,f"{mcs['risk_pct']:.2f}%",norm_f)
            ws2.write(row,4,mcs["description"],wrap_f); ws2.set_row(row,30); row += 1

        # Importance measures table
        row += 1
        ws2.merge_range(f"A{row}:E{row}", "IMPORTANCE MEASURES — Maintenance Prioritization", hdr_f); row += 1
        ws2.write(row,0,"Rank",hdr_f); ws2.write(row,1,"Event / Component",hdr_f)
        ws2.write(row,2,"Probability",hdr_f); ws2.write(row,3,"Criticality Index",hdr_f)
        ws2.write(row,4,"Recommended Action",hdr_f); row += 1

        for item in fta.get("risk_ranking",[]):
            sfmt = sev_fmt(item.get("severity","medium"))
            ws2.write(row,0,item["rank"],norm_f)
            ws2.write(row,1,item["name"],bold_f)
            ws2.write(row,2,f"{item['probability']:.4f}",norm_f)
            ws2.write(row,3,f"{item['criticality']:.6f}",sfmt)
            ws2.write(row,4,item.get("corrective_action","Inspect and maintain"),wrap_f)
            ws2.set_row(row,40); row += 1

        # ══════════════════════════════════════════════════════════════════
        # SHEET 3 — FMEA TABLE
        # ══════════════════════════════════════════════════════════════════
        ws3 = wb.add_worksheet("3-FMEA Table")
        writer.sheets["3-FMEA Table"] = ws3
        ws3.set_column("A:A", 18); ws3.set_column("B:B", 22)
        ws3.set_column("C:D", 28); ws3.set_column("E:G", 8)
        ws3.set_column("H:H", 8);  ws3.set_column("I:I", 22)
        ws3.set_column("J:J", 35); ws3.set_column("K:K", 20)
        ws3.write("A1", "FMEA — Failure Mode and Effects Analysis (IEC 60812)", title_f)
        ws3.merge_range("A2:K2",
            "RPN = Severity × Occurrence × Detection. CRITICAL: RPN≥200. HIGH: RPN≥125. "
            "Target: all RPN_revised < 100.", italic_f)

        # FMEA Summary
        summ = fmea.get("summary",{})
        row = 4
        ws3.merge_range(f"A{row}:K{row}", "FMEA RISK SUMMARY", hdr_f); row += 1
        ws3.write(row,0,"Total FM",hdr_f); ws3.write(row,1,"CRITICAL (≥200)",hdr_f)
        ws3.write(row,2,"HIGH (≥125)",hdr_f); ws3.write(row,3,"MEDIUM (≥60)",hdr_f)
        ws3.write(row,4,"LOW (<60)",hdr_f); ws3.write(row,5,"Max RPN",hdr_f)
        ws3.write(row,6,"Avg RPN",hdr_f); ws3.write(row,7,"Pareto: top X% → 80% risk",hdr_f)
        ws3.merge_range(row,7,row,10,"",hdr_f); row += 1
        ws3.write(row,0,summ.get("n_failure_modes",0),bold_f)
        ws3.write(row,1,summ.get("n_critical",0),sev_fmt("critical"))
        ws3.write(row,2,summ.get("n_high",0),sev_fmt("high"))
        ws3.write(row,3,summ.get("n_medium",0),sev_fmt("medium"))
        ws3.write(row,4,summ.get("n_low",0),sev_fmt("low"))
        ws3.write(row,5,summ.get("max_rpn",0),bold_f)
        ws3.write(row,6,summ.get("avg_rpn",0),bold_f)
        pareto_msg = f"{summ.get('pareto_pct',0):.0f}% of failure modes = 80% of risk"
        ws3.merge_range(row,7,row,10,pareto_msg,bold_f); row += 2

        # FMEA table headers
        fmea_hdrs = ["FM ID","Component","Failure Mode","Effect on System",
                     "S","O","D","RPN","Detection Method","Recommended Action",
                     "Responsible / Date"]
        for col, h in enumerate(fmea_hdrs):
            ws3.write(row,col,h,hdr_f)
        row += 1

        for fm in fmea.get("all_failure_modes",[]):
            rpn = fm.get("RPN",0)
            risk = fm.get("risk_level","LOW")
            rfmt = sev_fmt(risk)
            ws3.write(row,0,fm.get("fm_id",""),norm_f)
            ws3.write(row,1,fm.get("component",""),bold_f)
            ws3.write(row,2,fm.get("failure_mode",""),wrap_f)
            ws3.write(row,3,fm.get("effect_system",""),wrap_f)
            ws3.write(row,4,fm.get("S",0),rfmt if fm.get("S",0)>=8 else norm_f)
            ws3.write(row,5,fm.get("O",0),rfmt if fm.get("O",0)>=7 else norm_f)
            ws3.write(row,6,fm.get("D",0),rfmt if fm.get("D",0)>=7 else norm_f)
            ws3.write(row,7,rpn,rfmt)
            ws3.write(row,8,fm.get("detection",""),wrap_f)
            ws3.write(row,9,fm.get("action",""),wrap_f)
            ws3.write(row,10,f"{fm.get('responsible','')} | {fm.get('target_date','')}",norm_f)
            ws3.set_row(row,40); row += 1

        # FMEA explanation
        row += 1
        ws3.merge_range(f"A{row}:K{row}", "HOW TO USE THIS FMEA TABLE", hdr_org); row += 1
        fmea_expl = [
            ("S — Severity (1-10)",
             "How serious is the effect if failure occurs? 10=hazardous without warning. "
             "7-8=high severity (production loss). Severity cannot be reduced without redesign."),
            ("O — Occurrence (1-10)",
             "How often does this failure cause occur? 10=almost inevitable. "
             "Reduce by: design change, better materials, process control, preventive maintenance."),
            ("D — Detection (1-10)",
             "How likely is failure detected before reaching customer? 1=almost certain detection. "
             "Reduce by: adding sensors, inspection protocols, online monitoring."),
            ("RPN Priority Action",
             "RPN≥200 CRITICAL: Stop production risk, immediate engineering review required. "
             "RPN≥125 HIGH: Action within 30 days, add to maintenance plan. "
             "RPN≥60 MEDIUM: Include in next PM cycle. RPN<60 LOW: Monitor."),
        ]
        ws3.write(row,0,"Parameter",hdr_org); ws3.write(row,1,"Meaning & Action",hdr_org)
        ws3.merge_range(row,1,row,10,"",hdr_org); row += 1
        for param, expl in fmea_expl:
            ws3.write(row,0,param,bold_f)
            ws3.merge_range(row,1,row,10,expl,wrap_f); ws3.set_row(row,40); row += 1

        # ══════════════════════════════════════════════════════════════════
        # SHEET 4 — SENSOR ANOMALIES
        # ══════════════════════════════════════════════════════════════════
        ws4 = wb.add_worksheet("4-Sensor Anomalies")
        writer.sheets["4-Sensor Anomalies"] = ws4
        ws4.set_column("A:A", 22); ws4.set_column("B:B", 25)
        ws4.set_column("C:D", 16); ws4.set_column("E:E", 40); ws4.set_column("F:F", 40)
        ws4.write("A1", "MULTI-SENSOR ANOMALY DETECTION", title_f)
        ws4.merge_range("A2:F2",
            "Z-score statistical detection + Isolation Forest (ML). "
            "Z-score > 2σ = Warning, > 3σ = Alarm, > 3.5σ or limit breach = Critical.", italic_f)

        # ML summary
        ml = sensor.get("ml",{})
        row = 4
        ws4.merge_range(f"A{row}:F{row}", "MACHINE LEARNING ANOMALY SUMMARY (Isolation Forest)", hdr_f)
        row += 1
        ws4.write(row,0,"Samples Analysed",hdr_f); ws4.write(row,1,"Anomalies Found",hdr_f)
        ws4.write(row,2,"Anomaly Rate",hdr_f); ws4.write(row,3,"Method",hdr_f)
        ws4.merge_range(row,3,row,5,"",hdr_f); row += 1
        ws4.write(row,0,ml.get("n_samples",0),bold_f)
        ws4.write(row,1,ml.get("n_anomalies",0),sev_fmt("critical" if ml.get("n_anomalies",0)>10 else "warn"))
        ws4.write(row,2,f"{ml.get('anomaly_rate_pct',0):.1f}%",bold_f)
        ws4.merge_range(row,3,row,5,"Isolation Forest (sklearn) — multivariate, unsupervised",norm_f)
        row += 2

        # Anomaly table
        ws4.merge_range(f"A{row}:F{row}", "DETECTED ANOMALIES — Z-Score Analysis", hdr_f); row += 1
        for col, h in enumerate(["Sensor","Sensor Name","Value","Z-Score","Probable Cause","Recommended Action"]):
            ws4.write(row,col,h,hdr_f)
        row += 1

        for an in sensor.get("anomalies",[]):
            sev = an.get("severity","warning")
            sfmt = sev_fmt(sev)
            ws4.write(row,0,an.get("sensor",""),norm_f)
            ws4.write(row,1,an.get("sensor",""),bold_f)
            ws4.write(row,2,an.get("value",""),norm_f)
            ws4.write(row,3,f"{an.get('zscore',0):.2f}σ",sfmt)
            ws4.write(row,4,an.get("cause",""),wrap_f)
            ws4.write(row,5,an.get("action",""),wrap_f)
            ws4.set_row(row,40); row += 1

        # Correlation table
        row += 1
        ws4.merge_range(f"A{row}:F{row}", "TOP SENSOR CORRELATIONS (Pearson + Lag Analysis)", hdr_f); row += 1
        for col, h in enumerate(["Sensor A","Sensor B","Pearson r","Interpretation","Causal Relationship",""]):
            ws4.write(row,col,h,hdr_f)
        row += 1

        for corr in sensor.get("top_correlations",[]):
            r = corr.get("pearson_r",0)
            abs_r = abs(r)
            rfmt = sev_fmt("critical") if abs_r>0.85 else (sev_fmt("high") if abs_r>0.7 else sev_fmt("low"))
            ws4.write(row,0,corr.get("sensor_a",""),norm_f)
            ws4.write(row,1,corr.get("sensor_b",""),norm_f)
            ws4.write(row,2,f"{r:.4f}",rfmt)
            ws4.write(row,3,corr.get("interpretation",""),wrap_f)
            ws4.merge_range(row,4,row,5,corr.get("cause_effect",""),wrap_f)
            ws4.set_row(row,35); row += 1

        # Explanation
        row += 1
        ws4.merge_range(f"A{row}:F{row}", "INTERPRETATION GUIDE", hdr_org); row += 1
        interp_items = [
            ("High correlation (|r|>0.8) + positive",
             "Both sensors degrade together → likely SAME root cause. "
             "Example: Bearing temperature + vibration both rising → bearing failure."),
            ("High correlation + negative",
             "One increases as other decreases → causal chain. "
             "Example: Suction pressure drops as flow decreases → filter clog upstream."),
            ("Lag analysis — A leads B by N samples",
             "A is the cause, B is the effect. "
             "Example: Vibration spike leads temperature rise by 30s → imbalance causes heating."),
            ("Low correlation (|r|<0.3)",
             "Independent sensors — different failure modes. "
             "Helps exclude causes: if bearing temp is not correlated with flow, leakage less likely."),
        ]
        ws4.write(row,0,"Pattern",hdr_org); ws4.write(row,1,"Meaning",hdr_org)
        ws4.merge_range(row,1,row,5,"",hdr_org); row += 1
        for pattern, meaning in interp_items:
            ws4.write(row,0,pattern,bold_f)
            ws4.merge_range(row,1,row,5,meaning,wrap_f); ws4.set_row(row,40); row += 1

        # ══════════════════════════════════════════════════════════════════
        # SHEET 5 — ROOT CAUSE RANKING
        # ══════════════════════════════════════════════════════════════════
        ws5 = wb.add_worksheet("5-Root Cause Ranking")
        writer.sheets["5-Root Cause Ranking"] = ws5
        ws5.set_column("A:A", 6); ws5.set_column("B:B", 28)
        ws5.set_column("C:C", 16); ws5.set_column("D:D", 14)
        ws5.set_column("E:E", 45); ws5.set_column("F:F", 20)
        ws5.write("A1", "BAYESIAN ROOT CAUSE RANKING", title_f)
        ws5.merge_range("A2:F2",
            "P(cause | evidence) ∝ P(evidence | cause) × P(cause). "
            "Posteriors computed from sensor anomaly evidence and historical failure priors.", italic_f)

        row = 4
        ws5.merge_range(f"A{row}:F{row}", "METHOD: Bayesian Inference", hdr_f); row += 1
        ws5.merge_range(row,0,row,5,
            "Algorithm: For each failure hypothesis, compute P(observed anomalies | this cause) × P(cause). "
            "Normalize over all hypotheses. Sensors with anomalies increase posterior for related causes. "
            "Temporal patterns (lags) used to infer cause-effect chain.",
            wrap_f); ws5.set_row(row,35); row += 2

        # Ranking table
        ws5.merge_range(f"A{row}:F{row}", "ROOT CAUSE HYPOTHESES — Ranked by Posterior Probability", hdr_f)
        row += 1
        for col, h in enumerate(["Rank","Root Cause","Probability (%)","Confidence",
                                   "Supporting Evidence","Urgency"]):
            ws5.write(row,col,h,hdr_f)
        row += 1

        for cause in causes:
            rank = cause.get("rank",0)
            prob = cause.get("probability_pct",0)
            conf = cause.get("confidence","low")
            urg  = cause.get("urgency","24h")
            evidence_str = "\n".join(cause.get("evidence",[]))
            cfmt = sev_fmt("critical" if conf=="high" else ("warn" if conf=="medium" else "low"))
            ufmt = sev_fmt(urg)

            ws5.write(row,0,rank,bold_f)
            ws5.write(row,1,cause.get("cause",""),bold_f if rank==1 else norm_f)
            ws5.write(row,2,f"{prob:.1f}%",cfmt)
            ws5.write(row,3,conf.upper(),cfmt)
            ws5.write(row,4,evidence_str,wrap_f)
            ws5.write(row,5,urg.upper(),ufmt)
            ws5.set_row(row,50); row += 1

        # Bar chart data sheet for probabilities
        cd = wb.add_worksheet("_RCData")
        writer.sheets["_RCData"] = cd
        for i, cause in enumerate(causes):
            cd.write(i,0,cause.get("cause","")[:20])
            cd.write(i,1,cause.get("probability_pct",0))

        chart_rc = wb.add_chart({"type":"bar"})
        chart_rc.add_series({
            "name": "Probability (%)",
            "categories": ["_RCData",0,0,len(causes)-1,0],
            "values":     ["_RCData",0,1,len(causes)-1,1],
            "fill": {"color":"#1a0a3d"},
        })
        chart_rc.set_title({"name":"Root Cause Probability Ranking"})
        chart_rc.set_x_axis({"name":"Probability (%)"})
        chart_rc.set_y_axis({"name":"Failure Hypothesis"})
        chart_rc.set_style(10)
        ws5.insert_chart(f"A{row+2}", chart_rc)

        # ══════════════════════════════════════════════════════════════════
        # SHEET 6 — CORRECTIVE ACTION PLAN
        # ══════════════════════════════════════════════════════════════════
        ws6 = wb.add_worksheet("6-Corrective Action Plan")
        writer.sheets["6-Corrective Action Plan"] = ws6
        ws6.set_column("A:A", 28); ws6.set_column("B:B", 60)
        ws6.set_column("C:C", 16); ws6.set_column("D:D", 22)
        ws6.set_column("E:E", 22); ws6.set_column("F:F", 18)
        ws6.set_row(0, 38)
        ws6.merge_range("A1:F1",
            "⚠️ CORRECTIVE ACTION PLAN — Root Cause Analysis — Step-by-Step Instructions",
            hdr_red)
        ws6.write("A2",
            f"Equipment: {equip.title()} | Analyst: Wassim BELAID | {now} | "
            f"Standard: ISO 9001:2015 Clause 10.2 | IEC 61025 | IEC 60812")

        # Column headers
        row = 4
        for col, h in enumerate(["Root Cause / Issue","Actions — Step by Step",
                                   "Priority","Expected Result","Verification Method","ISO Reference"]):
            ws6.write(row,col,h,hdr_f)
        row += 1

        prio_label = {"immediate":"🔴 IMMEDIATE","24h":"🟠 24 HOURS","planned":"🟢 PLANNED"}
        prio_fmt_map = {"immediate": sev_fmt("critical"), "24h": sev_fmt("high"), "planned": sev_fmt("low")}

        for cause in causes:
            steps_text = "\n".join([f"• {s}" for s in cause.get("steps",[])])
            urg = cause.get("urgency","24h")

            ws6.write(row,0,
                f"[Rank {cause.get('rank',0)}] {cause.get('cause','')} "
                f"({cause.get('probability_pct',0):.0f}% probability)",
                bold_f)
            ws6.write(row,1,steps_text,step_f)
            ws6.write(row,2,prio_label.get(urg,""),prio_fmt_map.get(urg,norm_f))
            ws6.write(row,3,cause.get("action","")[:80],wrap_f)
            ws6.write(row,4,
                f"Re-measure {', '.join(cause.get('evidence',['sensors'])[:2])} "
                f"after repair to confirm resolution",wrap_f)
            ws6.write(row,5,cause.get("iso_ref","ISO 9001"),ref_f)
            ws6.set_row(row,90); row += 1

        # Add FMEA top actions
        row += 1
        ws6.merge_range(f"A{row}:F{row}", "FMEA HIGH-PRIORITY ACTIONS (CRITICAL + HIGH RPN)", hdr_red)
        row += 1
        for col, h in enumerate(["Component","Failure Mode","RPN","Action","Responsible","Target Date"]):
            ws6.write(row,col,h,hdr_f)
        row += 1
        for fm in fmea.get("top_failure_modes",[])[:8]:
            rpn = fm.get("RPN",0)
            rfmt = sev_fmt("critical" if rpn>=200 else ("high" if rpn>=125 else "medium"))
            ws6.write(row,0,fm.get("component",""),bold_f)
            ws6.write(row,1,fm.get("failure_mode",""),wrap_f)
            ws6.write(row,2,rpn,rfmt)
            ws6.write(row,3,fm.get("recommended_action","")[:80],wrap_f)
            ws6.write(row,4,fm.get("responsible",""),norm_f)
            ws6.write(row,5,fm.get("target_date","30 days") if isinstance(fm.get("target_date",""),str) else "30 days",norm_f)
            ws6.set_row(row,45); row += 1

        # Process note
        row += 1
        ws6.merge_range(row,0,row,5,
            "PROCESS: Implement actions → re-measure sensors → re-run RCA → confirm closure. "
            "All actions must be recorded in CMMS with date, technician, and verification result.",
            F(bold=True, bg_color="#e8f0fe", font_color="#1a0a3d", border=2,
              text_wrap=True, font_size=11))
        ws6.set_row(row,35)

        # ══════════════════════════════════════════════════════════════════
        # SHEET 7 — STANDARDS & AUDIT TRAIL
        # ══════════════════════════════════════════════════════════════════
        ws7 = wb.add_worksheet("7-Standards & Audit")
        writer.sheets["7-Standards & Audit"] = ws7
        ws7.set_column("A:A", 22); ws7.set_column("B:C", 35)
        ws7.write("A1", "STANDARDS APPLIED & AUDIT TRAIL", title_f)

        row = 3
        ws7.merge_range(f"A{row}:C{row}", "INTERNATIONAL STANDARDS USED IN THIS ANALYSIS", hdr_f); row += 1
        standards = [
            ("IEC 61025:2006",   "Fault Tree Analysis (FTA)",
             "Boolean gate logic, minimal cut sets, probability propagation"),
            ("IEC 60812:2018",   "FMEA Procedure",
             "AIAG severity/occurrence/detection scales, RPN calculation"),
            ("ISO 9001:2015",    "Quality Management",
             "Clause 10.2: Corrective action process, nonconformity management"),
            ("ISO 13374:2003",   "Condition Monitoring",
             "Sensor data acquisition, anomaly detection, reporting"),
            ("ISO 10816-3:2009", "Vibration — Industrial Machines",
             "Vibration severity zones A/B/C/D for acceptance criteria"),
            ("ISO 1940:2003",    "Balancing Quality",
             "G2.5 grade for normal machines, G1.0 for precision rotors"),
            ("IEC 60034-1:2017", "Rotating Electrical Machines",
             "Motor protection, overload definition, insulation classes"),
            ("ISO 13706:2005",   "Air-Cooled Heat Exchangers",
             "Cooler design, fouling factors, inspection standards"),
        ]
        ws7.write(row,0,"Standard",hdr_f); ws7.write(row,1,"Title",hdr_f)
        ws7.write(row,2,"Application in this RCA",hdr_f); row += 1
        for std, title, app in standards:
            ws7.write(row,0,std,bold_f)
            ws7.write(row,1,title,norm_f)
            ws7.write(row,2,app,wrap_f); ws7.set_row(row,35); row += 1

        # Audit trail
        row += 1
        ws7.merge_range(f"A{row}:C{row}", "AUDIT TRAIL", hdr_f); row += 1
        ws7.write(row,0,"Item",hdr_f); ws7.write(row,1,"Details",hdr_f)
        ws7.write(row,2,"Verification",hdr_f); row += 1
        audit = [
            ("Analysis Date",        now,                                  "Automated timestamp"),
            ("Analyst",              "Wassim BELAID — HES-SO Lausanne",    "Electronic signature"),
            ("Equipment",            equip.title(),                         "CMMS tag"),
            ("Fault scenario tested",fault.replace("_"," ").title(),       "Simulation parameter"),
            ("FTA method",           "IEC 61025 — Boolean algebra, MCS",   "Standard applied"),
            ("FMEA method",          "IEC 60812 — AIAG scales, S×O×D",     "Standard applied"),
            ("ML method",            "Isolation Forest (sklearn 1.4)",      "Python 3.10+"),
            ("Statistical method",   "Pearson/Spearman + lag analysis",     "scipy.stats"),
            ("Bayesian method",      "Prior × Likelihood → Posterior",      "Manual calculation"),
            ("Report generated",     datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "Automated"),
        ]
        for item, detail, verif in audit:
            ws7.write(row,0,item,bold_f); ws7.write(row,1,detail,norm_f)
            ws7.write(row,2,verif,italic_f); row += 1

    output.seek(0)
    return output.read()


def generate_pdf_report(rca_results: Dict) -> bytes:
    """Generate detailed PDF RCA report."""
    now    = rca_results.get("run_time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    equip  = rca_results.get("equipment","compressor")
    fault  = rca_results.get("fault_injected","unknown")
    fta    = rca_results.get("fta", {})
    fmea   = rca_results.get("fmea",{})
    sensor = rca_results.get("sensor",{})
    causes = rca_results.get("root_causes",[])
    concl  = rca_results.get("top_conclusion",{})

    top_cause = concl.get("cause","Unknown")
    top_prob  = concl.get("probability_pct",0)
    urgency   = concl.get("urgency","24h")
    urg_color = {"immediate":"#b71c1c","24h":"#e65100","planned":"#1b5e20"}.get(urgency,"#e65100")
    urg_bg    = {"immediate":"#ffebee","24h":"#fff3e0","planned":"#e8f5e9"}.get(urgency,"#fff3e0")

    summ = fmea.get("summary",{})

    html = f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>
body{{font-family:Arial,sans-serif;margin:28px;color:#1a1a1a;font-size:10.5px;line-height:1.5;}}
h1{{color:#1a0a3d;font-size:18px;border-bottom:4px solid #1a0a3d;padding-bottom:5px;margin:0 0 5px 0;}}
h2{{color:#1a0a3d;font-size:13px;margin-top:18px;border-bottom:2px solid #ccc;padding-bottom:3px;}}
h3{{color:#333;font-size:11px;margin:10px 0 4px 0;}}
.header{{background:linear-gradient(135deg,#1a0a3d 0%,#4a148c 100%);color:white;padding:14px 18px;border-radius:8px;margin-bottom:14px;}}
.header h1{{color:white;border-color:rgba(255,255,255,0.3);}}
.header p{{margin:2px 0;font-size:9px;opacity:0.9;}}
.conclusion{{background:{urg_bg};border:3px solid {urg_color};border-radius:8px;
             padding:12px 16px;margin:10px 0;}}
.conclusion h3{{color:{urg_color};font-size:14px;margin:0 0 6px 0;}}
.kpi-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:7px;margin:10px 0;}}
.kpi{{background:#f5f0ff;border-left:5px solid #4a148c;padding:8px;border-radius:3px;}}
.kpi-val{{font-size:16px;font-weight:bold;color:#1a0a3d;}}
.kpi-lbl{{font-size:8px;color:#666;}}
table{{width:100%;border-collapse:collapse;margin:7px 0;font-size:9.5px;}}
th{{background:#1a0a3d;color:white;padding:5px;text-align:left;font-size:9.5px;}}
td{{padding:4px 5px;border-bottom:1px solid #eee;vertical-align:top;}}
tr:nth-child(even){{background:#fafafa;}}
.badge{{display:inline-block;padding:1px 6px;border-radius:6px;font-weight:bold;font-size:9px;}}
.crit{{background:#ffcdd2;color:#b71c1c;}}.high{{background:#fff9c4;color:#f57f17;}}
.med{{background:#fff3e0;color:#e65100;}}.low{{background:#e8f5e9;color:#1b5e20;}}
.imm{{background:#ffcdd2;color:#b71c1c;}}
.step{{background:#f5f5f5;border-left:3px solid #1a0a3d;padding:4px 8px;
       margin:3px 0;border-radius:0 3px 3px 0;font-size:9.5px;}}
.expl{{background:#f5f0ff;border-left:4px solid #7b1fa2;padding:8px 10px;
       border-radius:0 4px 4px 0;margin:5px 0;font-size:9.5px;}}
.action-box{{border:2px solid #b71c1c;border-radius:7px;padding:10px;margin:10px 0;}}
.rec{{border-left:6px solid;padding:8px 10px;margin:7px 0;border-radius:0 5px 5px 0;}}
.rec-immediate{{border-color:#b71c1c;background:#fff5f5;}}
.rec-24h{{border-color:#e65100;background:#fff8f0;}}
.rec-planned{{border-color:#1b5e20;background:#f1f8e9;}}
.two-col{{display:grid;grid-template-columns:1fr 1fr;gap:12px;}}
.info-box{{background:#f5f5f5;padding:7px 9px;border-radius:5px;font-size:9.5px;}}
.footer{{margin-top:20px;font-size:8.5px;color:#888;border-top:1px solid #ddd;padding-top:7px;text-align:center;}}
.page-break{{page-break-before:always;margin-top:14px;}}
</style></head><body>

<div class="header">
  <h1>🔍 Root Cause Analysis Report</h1>
  <p>Equipment: <strong>{equip.upper()}</strong> | Fault: <strong>{fault.replace("_"," ").title()}</strong></p>
  <p>Method: FTA (IEC 61025) + FMEA (IEC 60812) + Multi-sensor Bayesian RCA</p>
  <p>Generated: <strong>{now}</strong> | Analyst: <strong>Wassim BELAID</strong></p>
</div>

<!-- CONCLUSION -->
<div class="conclusion">
  <h3>⚠️ ROOT CAUSE IDENTIFIED: {top_cause.upper()} — {top_prob:.0f}% Probability</h3>
  <p><strong>Urgency: {urgency.upper()}</strong> | {concl.get("immediate_action","")}</p>
</div>

<!-- KPIs -->
<h2>1. Analysis Summary</h2>
<div class="kpi-grid">
  <div class="kpi"><div class="kpi-val">{fta.get("top_event_probability",0):.2e}</div>
    <div class="kpi-lbl">FTA Top Event Probability</div></div>
  <div class="kpi"><div class="kpi-val">{fta.get("n_single_point_failures",0)}</div>
    <div class="kpi-lbl">Single Point Failures (SPOF)</div></div>
  <div class="kpi"><div class="kpi-val">{summ.get("n_critical",0)}</div>
    <div class="kpi-lbl">FMEA Critical (RPN≥200)</div></div>
  <div class="kpi"><div class="kpi-val">{sensor.get("n_anomalies",0)}</div>
    <div class="kpi-lbl">Sensor Anomalies Detected</div></div>
  <div class="kpi"><div class="kpi-val">{summ.get("max_rpn",0)}</div>
    <div class="kpi-lbl">Max RPN (FMEA)</div></div>
  <div class="kpi"><div class="kpi-val">{sensor.get("ml",{}).get("anomaly_rate_pct",0):.1f}%</div>
    <div class="kpi-lbl">ML Anomaly Rate</div></div>
  <div class="kpi"><div class="kpi-val">{fta.get("n_minimal_cut_sets",0)}</div>
    <div class="kpi-lbl">FTA Minimal Cut Sets</div></div>
  <div class="kpi"><div class="kpi-val">{len(causes)}</div>
    <div class="kpi-lbl">Root Cause Hypotheses</div></div>
</div>

<!-- FTA -->
<h2>2. Fault Tree Analysis (FTA) — IEC 61025</h2>
<div class="expl">
<strong>What is FTA?</strong> Deductive, top-down analysis starting from the system failure (top event)
and working down to basic causes. Boolean gates (AND/OR) model how component failures combine.
Minimal Cut Sets (MCS) are the minimal combinations sufficient to cause system failure.
Order-1 MCS = Single Point of Failure — eliminate first. The system probability is computed
by propagating component failure probabilities through the tree.
</div>
<table>
<tr><th>MCS #</th><th>Order</th><th>Probability</th><th>Risk %</th><th>Description</th></tr>"""

    for mcs in fta.get("minimal_cut_sets",[]):
        sev = "crit" if mcs["order"]==1 else ("high" if mcs["order"]==2 else "med")
        html += f"""<tr><td>{mcs["id"]}</td>
  <td><span class="badge {sev}">Order {mcs["order"]}</span></td>
  <td>{mcs["probability"]:.2e}</td><td>{mcs["risk_pct"]:.2f}%</td>
  <td>{mcs["description"]}</td></tr>"""

    html += f"""</table>

<h2>3. FMEA — Risk Priority Numbers</h2>
<div class="expl">
<strong>RPN = Severity × Occurrence × Detection (AIAG scale 1-10).</strong>
RPN≥200: CRITICAL — immediate engineering action required.
RPN≥125: HIGH — action within 30 days. RPN≥60: MEDIUM — next PM cycle.
</div>
<table>
<tr><th>Component</th><th>Failure Mode</th><th>S</th><th>O</th><th>D</th>
    <th>RPN</th><th>Risk</th><th>Action</th></tr>"""

    for fm in fmea.get("top_failure_modes",[])[:10]:
        rpn = fm.get("RPN",0)
        risk = fm.get("risk_level","LOW")
        rcls = {"CRITICAL":"crit","HIGH":"high","MEDIUM":"med","LOW":"low"}.get(risk,"med")
        html += f"""<tr>
  <td><strong>{fm.get("component","")}</strong></td>
  <td>{fm.get("failure_mode","")}</td>
  <td>{fm.get("S",0)}</td><td>{fm.get("O",0)}</td><td>{fm.get("D",0)}</td>
  <td><span class="badge {rcls}">{rpn}</span></td>
  <td><span class="badge {rcls}">{risk}</span></td>
  <td>{fm.get("recommended_action","")[:60]}...</td></tr>"""

    html += f"""</table>

<h2>4. Sensor Anomaly Analysis</h2>
<table>
<tr><th>Sensor</th><th>Value</th><th>Z-Score</th><th>Severity</th>
    <th>Probable Cause</th><th>Recommended Action</th></tr>"""

    for an in sensor.get("anomalies",[]):
        sev = an.get("severity","warning")
        scls = {"critical":"crit","alarm":"high","warning":"med"}.get(sev,"med")
        html += f"""<tr>
  <td><strong>{an.get("sensor","")}</strong></td>
  <td>{an.get("value","")}</td>
  <td><span class="badge {scls}">{an.get("zscore",0):.2f}σ</span></td>
  <td><span class="badge {scls}">{sev.upper()}</span></td>
  <td>{an.get("cause","")}</td>
  <td>{an.get("action","")}</td></tr>"""

    html += f"""</table>

<div class="page-break">
<h2>5. Root Cause Ranking — Bayesian Inference</h2>
<div class="expl">
<strong>Bayesian formula:</strong> P(cause | sensor anomalies) ∝ P(anomalies | cause) × P(cause prior).
Posterior probability shows the most likely root cause given all observed evidence.
Confidence reflects how strongly evidence discriminates between hypotheses.
</div>
<table>
<tr><th>Rank</th><th>Root Cause</th><th>Probability</th><th>Confidence</th>
    <th>Key Evidence</th><th>Urgency</th></tr>"""

    for cause in causes:
        prob = cause.get("probability_pct",0)
        conf = cause.get("confidence","low")
        urg  = cause.get("urgency","24h")
        ccls = "crit" if conf=="high" else ("high" if conf=="medium" else "low")
        ucls = "imm" if urg=="immediate" else ("high" if urg=="24h" else "low")
        ev_str = " | ".join(cause.get("evidence",["—"])[:2])
        html += f"""<tr>
  <td><strong>#{cause.get("rank","")}</strong></td>
  <td><strong>{cause.get("cause","")}</strong></td>
  <td><span class="badge {ccls}">{prob:.1f}%</span></td>
  <td><span class="badge {ccls}">{conf.upper()}</span></td>
  <td>{ev_str}</td>
  <td><span class="badge {ucls}">{urg.upper()}</span></td></tr>"""

    html += f"""</table>

<div class="action-box">
<h2>⚠️ 6. Corrective Action Plan — Step-by-Step Instructions</h2>
<p style="color:#b71c1c;font-weight:bold;">
All actions below are required per ISO 9001:2015 Clause 10.2 — Corrective Action.
Record completion in CMMS with date, technician ID, and before/after measurements.
</p>"""

    for cause in causes:
        urg  = cause.get("urgency","24h")
        css  = f"rec-{urg}"
        icon = {"immediate":"🔴","24h":"🟠","planned":"🟢"}.get(urg,"⚪")
        steps = cause.get("steps",[])
        html += f"""
<div class="rec {css}">
  <strong style="font-size:11px">{icon} [{urg.upper()}] #{cause.get("rank",0)} — {cause.get("cause","")} ({cause.get("probability_pct",0):.0f}%)</strong><br>
  <em>{cause.get("action","")[:120]}</em><br>"""
        for step in steps:
            html += f'<div class="step">{step}</div>'
        html += f"""
  <div style="margin-top:4px;font-size:9px;color:#555">
    📋 <strong>Reference:</strong> {cause.get("iso_ref","ISO 9001")}
  </div>
</div>"""

    # Top FMEA actions
    html += """
</div>
<h2>7. FMEA — Critical Actions Required</h2>
<table>
<tr><th>Component</th><th>RPN</th><th>Action</th><th>Responsible</th><th>Deadline</th></tr>"""
    for fm in fmea.get("top_failure_modes",[])[:8]:
        rpn = fm.get("RPN",0)
        rcls = "crit" if rpn>=200 else ("high" if rpn>=125 else "med")
        html += f"""<tr>
  <td><strong>{fm.get("component","")}</strong></td>
  <td><span class="badge {rcls}">{rpn}</span></td>
  <td>{fm.get("recommended_action","")}</td>
  <td>{fm.get("responsible","")}</td>
  <td>{fm.get("target_date","30 days") if isinstance(fm.get("target_date",""),str) else "30 days"}</td></tr>"""

    html += f"""</table>

<div class="footer">
  <p>🔍 Root Cause Analysis System | IEC 61025 (FTA) | IEC 60812 (FMEA) | ISO 9001:2015 Clause 10.2</p>
  <p>Report ID: RCA-{datetime.now().strftime('%Y%m%d%H%M%S')} | {now}</p>
  <p>Wassim BELAID — MSc Electrical Engineering, HES-SO Lausanne, Switzerland</p>
</div>
</body></html>"""

    try:
        from weasyprint import HTML as WeasyHTML
        return WeasyHTML(string=html).write_pdf()
    except ImportError:
        pass
    return html.encode("utf-8")


def get_file_extension(content: bytes) -> str:
    return "pdf" if content[:4] == b"%PDF" else "html"
