# 🔍 Root Cause Analysis (RCA) System

[![Python](https://img.shields.io/badge/Python-3.10+-blue)](https://python.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32+-red)](https://streamlit.io)
[![IEC 61025](https://img.shields.io/badge/IEC-61025%20FTA-purple)](https://iec.ch)
[![IEC 60812](https://img.shields.io/badge/IEC-60812%20FMEA-orange)](https://iec.ch)

> Automated Root Cause Analysis combining FTA (IEC 61025), FMEA (IEC 60812), multi-sensor correlation (Z-score + Isolation Forest) and Bayesian root cause inference — with downloadable Excel + PDF reports.

## 🚀 Quick Start
```bash
pip install -r requirements.txt
streamlit run dashboard/app.py
```

## Features
- **FTA** — Boolean fault tree, minimal cut sets, Birnbaum/FV/Criticality importance
- **FMEA** — 10 failure modes, AIAG scales, RPN before/after, Pareto analysis
- **Sensor correlation** — Z-score, Isolation Forest ML, Pearson+Spearman+lag analysis
- **Bayesian RCA** — Posterior probability ranking of failure hypotheses
- **Excel (7 sheets)** — FTA, FMEA, anomalies, causes, action plan, audit trail
- **PDF report** — Complete report with equations, tables and step-by-step actions

## Author
**Wassim BELAID** — MSc Electrical Engineering, HES-SO Lausanne
