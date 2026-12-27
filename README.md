<<<<<<< HEAD
# Zippto Night Owl — End-to-End Data Analytics & BI Platform

## Executive Summary
Zippto launched **Night Owl** (00:00–04:00 IST delivery across 16 night-enabled stores in Bengaluru, Mumbai, Gurugram, and Hyderabad) on **28 September 2026**. Using 16 weeks of order data (340,249 raw rows → 316,981 cleaned delivered orders), PostgreSQL, Python statistical modeling, and an 8-page Streamlit BI dashboard, this project evaluates financial sustainability and the free-delivery experiment.

### Key Recommendation
**Optimize Selectively & Discontinue Free Delivery Immediately:**
- **Bengaluru (-₹1.77/order)** and **Mumbai (-₹9.41/order)** are near break-even (~40–45 orders/store-night vs. 47.2 break-even).
- **Hyderabad (-₹52.14/order)** and **Gurugram (-₹50.65/order)** operate at ~23 orders/store-night and drive **83.8%** of total night losses (-₹631,513 total).
- **Free Delivery** lifted night orders/assigned user by **+14.85%** overall, but **cut variable contribution/user by -30.96%** (p < 0.0001) and suffered complete **novelty decay** from **+36.57% (Week 9)** to **-0.03% (Week 16)**.

## Project Structure
- `src/data_exploration.py` — Phase 1 EDA & data dictionary/missing-value summary
- `src/data_cleaning.py` — Phase 2 reproducible cleaning pipeline (UTC→IST, city standardization, deduplication, test removal, refund linkage)
- `src/database.py` & `sql/schema.sql` — Phase 3 PostgreSQL schema & fast `COPY` loader
- `sql/business_questions.sql` & `src/run_business_questions.py` — Phase 4 SQL answers for all 12 business questions
- `src/unit_economics.py` — Phase 5 store-night cost allocation & unit economics
- `src/experiment_analysis.py` — Phase 6 randomization validation, ITT testing & novelty decay
- `src/bonus_analyses.py` — Phase 8 daytime behaviour of night users & 4-week Holt-Winters forecast
- `dashboard/app.py` — Phase 7 & 8 interactive 8-page Streamlit dashboard (`ZIPTO | NIGHT OWL ANALYTICS`)
- `src/report_generator.py` — Phase 9 & 10 one-page CFO Memo (`outputs/cfo_memo.pdf`) & Full Report (`outputs/final_analysis_report.pdf`)
- `tests/test_pipeline.py` — Phase 11 automated pytest validation suite

## How to Run
```bash
pip install -r requirements.txt
python src/data_exploration.py
python src/data_cleaning.py
python src/database.py
python -m src.run_business_questions
python -m src.unit_economics
python -m src.experiment_analysis
python -m src.bonus_analyses
python -m src.report_generator
python -m pytest -v
streamlit run dashboard/app.py
```
=======
# nightowl
>>>>>>> bd38340cf18ae815e40f8d289fa3fb701234d282
