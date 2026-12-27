"""Phase 9 & 10: Generate One-Page CFO Decision Memo PDF and Final Analysis Report PDF."""

from pathlib import Path
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

OUT_DIR = Path("outputs")
TABLES_DIR = OUT_DIR / "tables"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def build_cfo_memo():
    pdf_path = OUT_DIR / "cfo_memo.pdf"
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("MemoTitle", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#0F172A"), spaceAfter=4)
    sub_style = ParagraphStyle("MemoSub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=8)
    h2_style = ParagraphStyle("MemoH2", parent=styles["Heading2"], fontSize=10.5, textColor=colors.HexColor("#0F172A"), spaceBefore=6, spaceAfter=3)
    body_style = ParagraphStyle("MemoBody", parent=styles["Normal"], fontSize=8.8, leading=11.8, textColor=colors.HexColor("#1E293B"), spaceAfter=4)

    story = []
    story.append(Paragraph("MEMORANDUM TO THE CHIEF FINANCIAL OFFICER", title_style))
    story.append(Paragraph("<b>To:</b> CFO, Zippto &nbsp;|&nbsp; <b>From:</b> Data Analytics &amp; BI Team &nbsp;|&nbsp; <b>Subject:</b> Night Owl (00:00–04:00 IST) Sustainability &amp; Free-Delivery Decision", sub_style))

    # 1. Executive Recommendation
    story.append(Paragraph("1. EXECUTIVE RECOMMENDATION: OPTIMIZE CITIES &amp; DISCONTINUE FREE DELIVERY", h2_style))
    story.append(Paragraph(
        "Do <b>not</b> shut down Night Owl globally, and do <b>not</b> expand it. Instead, <b>optimize selectively</b>: "
        "(1) <b>Continue</b> night operations in <b>Bengaluru</b> and <b>Mumbai</b> (near break-even at ₹-1.77 and ₹-9.41/order), "
        "(2) <b>Pause or consolidate</b> night stores in <b>Hyderabad</b> (₹-52.14/order) and <b>Gurugram</b> (₹-50.65/order), which drive 83.8% of night losses, and "
        "(3) <b>Discontinue the free-delivery subsidy immediately</b>, as it reduces variable contribution per user by 31% and decays to 0% lift by Week 16.",
        body_style,
    ))

    # 2. Three Strongest Pieces of Evidence
    story.append(Paragraph("2. THREE STRONGEST PIECES OF EVIDENCE", h2_style))
    story.append(Paragraph(
        "• <b>Fixed-Cost Density Gap:</b> Night orders generate positive variable margin (+₹48.71/order before store rent), requiring <b>47.2 orders/store-night</b> to cover the ₹2,300 fixed store-night cost. Bengaluru averages <b>45.0</b> orders/store-night (store SBEN01 is already profitable at +₹0.25/order), whereas Hyderabad (22.6) and Gurugram (23.4) sit at half the break-even density.<br/>"
        "• <b>Free Delivery Destroys Margin &amp; Fades:</b> While free delivery lifted night orders/user by +14.85% overall (0.7467 vs 0.6501, p &lt; 0.0001), it cut night variable contribution/assigned user by <b>-30.96%</b> (₹27.82 vs ₹40.30, p &lt; 0.0001) and showed a pure novelty effect—weekly lift decayed from <b>+36.6% (Week 9)</b> to <b>-0.03% (Week 16)</b>.<br/>"
        "• <b>No Daytime Halo Effect:</b> Night users place the exact same number of daytime orders as day-only users (3.439 vs 3.437 orders/user, p = 0.960), meaning night losses cannot be justified as daytime customer acquisition.",
        body_style,
    ))

    # 3. Night-Time Profitability & City Summary Table
    story.append(Paragraph("3. NIGHT PROFITABILITY &amp; CITY-LEVEL OPPORTUNITIES / RISKS (POST-LAUNCH, 56 NIGHTS)", h2_style))
    tbl_data = [
        ["Segment / City", "Orders", "Orders / Store-Night", "Net Revenue", "Fixed Store Cost", "Contribution", "Contrib / Order"],
        ["Night Total (16 stores)", "29,343", "32.75", "₹3,336,582", "₹2,060,800", "-₹631,513", "-₹21.52"],
        ["Bengaluru (4 stores)", "10,070", "44.96", "₹1,151,934", "₹515,200", "-₹17,816", "-₹1.77"],
        ["Mumbai (4 stores)", "8,973", "40.06", "₹1,014,023", "₹515,200", "-₹84,422", "-₹9.41"],
        ["Gurugram (4 stores)", "5,239", "23.39", "₹590,355", "₹515,200", "-₹265,380", "-₹50.65"],
        ["Hyderabad (4 stores)", "5,061", "22.59", "₹580,269", "₹515,200", "-₹263,896", "-₹52.14"],
        ["Day Total (Reference)", "144,383", "N/A", "₹20,067,265", "₹0", "+₹14,030,314", "+₹97.17"],
    ]
    t = Table(tbl_data, colWidths=[1.45 * inch, 0.65 * inch, 1.05 * inch, 0.85 * inch, 0.9 * inch, 0.85 * inch, 0.85 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    story.append(t)
    story.append(Spacer(1, 5))

    # 4. Operational Risks & Next Steps
    story.append(Paragraph("4. KEY OPERATIONAL RISKS", h2_style))
    story.append(Paragraph(
        "• <b>Elevated Night Refund Rate:</b> Night refund rate is <b>2.72%</b> vs <b>1.81%</b> during daytime (+50% higher), eroding effective margin.<br/>"
        "• <b>Lower Basket Size:</b> Night AOV is <b>₹475.08</b> vs <b>₹575.30</b> daytime (-17.4%), while rider cost is 71% higher (₹58 vs ₹34).",
        body_style,
    ))

    story.append(Paragraph("5. RECOMMENDED NEXT STEPS (30-DAY ACTION PLAN)", h2_style))
    story.append(Paragraph(
        "1. <b>End Free Delivery Immediately:</b> Restore standard ₹25 night delivery fee across all users (saves ~₹12.48 variable margin/user).<br/>"
        "2. <b>Consolidate Hyderabad &amp; Gurugram:</b> Reduce from 4 to 1–2 hub stores per city (or pause 00:00–04:00) until demand exceeds 47 orders/store-night.<br/>"
        "3. <b>Lift Night AOV in Bengaluru &amp; Mumbai:</b> Introduce a ₹499 minimum cart or bundle promos to push Bengaluru &amp; Mumbai above 48 orders/store-night.",
        body_style,
    ))

    doc.build(story)
    print(f"Generated {pdf_path}")


def build_final_report():
    pdf_path = OUT_DIR / "final_analysis_report.pdf"
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=0.6 * inch, rightMargin=0.6 * inch, topMargin=0.55 * inch, bottomMargin=0.55 * inch)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=16, textColor=colors.HexColor("#0F172A"), spaceAfter=8)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#0F172A"), spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=colors.HexColor("#1E293B"), spaceAfter=6)

    story = []
    story.append(Paragraph("ZIPTO NIGHT OWL — END-TO-END ANALYTICS &amp; BI REPORT", h1))
    story.append(Paragraph("Comprehensive Data Quality, SQL Analysis, Unit Economics, Experimentation &amp; Forecasting", body))

    # Section 1: Data Quality
    story.append(Paragraph("1. Data Cleaning &amp; Quality Audit", h2))
    dq = pd.read_csv(TABLES_DIR.parent.parent / "data/processed/data_quality_report.csv")
    dq_data = [["Issue", "Before", "Affected", "After"]] + [
        [r["Issue"], f"{int(r['Rows Before']):,}", f"{int(r['Rows Affected']):,}", f"{int(r['Rows After']):,}"]
        for _, r in dq.iterrows()
    ]
    t1 = Table(dq_data, colWidths=[2.7 * inch, 1.1 * inch, 1.1 * inch, 1.1 * inch])
    t1.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
    ]))
    story.append(t1)
    story.append(Paragraph("Final cleaned dataset: <b>335,647</b> records (<b>316,981</b> DELIVERED, <b>10,005</b> REFUNDED, <b>8,661</b> CANCELLED).", body))

    # Section 2: 12 Business Questions
    story.append(Paragraph("2. The 12 Business Questions (SQL Results)", h2))
    bq = pd.read_csv(OUT_DIR / "business_questions_answers.csv")
    for _, r in bq.iterrows():
        story.append(Paragraph(f"<b>Q{int(r['question_number'])}. {r['business_question']}</b><br/>Answer: {r['final_answer']}<br/><i>{r['business_interpretation']}</i>", body))

    story.append(PageBreak())

    # Section 3: Unit Economics & Experiment
    story.append(Paragraph("3. Unit Economics &amp; Experiment Summary", h2))
    story.append(Paragraph(
        "• <b>Night vs Day:</b> Night contribution is <b>-₹21.52/order</b> (-₹631,513 total) vs Day <b>+₹97.17/order</b> (+₹14.03M total).<br/>"
        "• <b>Store-Night Break-Even:</b> At ₹48.71 variable margin/order, each night-enabled store needs <b>47.2 orders/night</b> to cover ₹2,300 fixed rent.<br/>"
        "• <b>Free-Delivery Experiment:</b> Randomization passed all balance checks (city p=0.4925, pre-orders p=0.8257). "
        "Order lift (+14.85%) decayed from +36.57% in Week 9 to -0.03% in Week 16, while night variable contribution/user fell -30.96% (p &lt; 0.0001).",
        body,
    ))

    # Section 4: Bonus Analyses
    story.append(Paragraph("4. Bonus Analyses: Daytime Behaviour &amp; 4-Week Forecast", h2))
    story.append(Paragraph(
        "• <b>Daytime Behaviour of Night Users:</b> Night users averaged 3.4391 daytime orders vs 3.4373 for day-only users (p = 0.9602). Night delivery does not drive daytime retention.<br/>"
        "• <b>4-Week Night Demand Forecast:</b> Holt-Winters (Additive, 7-day seasonality) achieved RMSE = 26.70 and MAPE = 4.61% on a 14-day holdout, forecasting <b>13,433 night orders</b> (~479.7/night) over the next 28 days.",
        body,
    ))

    # Section 5: AI Judgment (Phase 10)
    story.append(Paragraph("5. AI Judgment &amp; Human Verification", h2))
    story.append(Paragraph(
        "<b>Where AI was used:</b> Rapidly scaffolding the EDA script, PostgreSQL schema, 12 analytical SQL queries, statistical testing, and Streamlit dashboard.<br/>"
        "<b>How outputs were validated:</b> Every SQL query was cross-checked against independent Python/Pandas aggregations and automated pytest assertions.<br/>"
        "<b>Observed Issue &amp; Correction:</b> During initial city standardization, a dictionary mapping failed on <b>9,041 rows</b> because raw city strings contained trailing whitespace (<code>'bengaluru '</code> and <code>'hyderabad '</code>) not visible in standard value counts. Additionally, inspecting <code>cost_sheet.json</code> revealed Net Revenue is <code>22% * (GMV - discount) + delivery_fee</code> rather than <code>GMV - discount</code>, and refund timestamps occur exactly +6 hours after the original order (which would misattribute night refunds to daytime if not joined via <code>base_order_id</code>).<br/>"
        "<b>Why human/empirical verification was necessary:</b> Inspecting raw file schemas, exact string representations, and domain formulas prevented catastrophic unit-economics and attribution errors.",
        body,
    ))

    doc.build(story)
    print(f"Generated {pdf_path}")


if __name__ == "__main__":
    build_cfo_memo()
    build_final_report()
