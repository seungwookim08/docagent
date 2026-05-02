"""
Generate a sample financial report PDF for demo purposes.

Creates a realistic-looking quarterly fund performance report
that can be used to demonstrate DocAgent's ingestion pipeline.
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def create_sample_pdf(output_path: str):
    """Create a sample quarterly fund report PDF using PyMuPDF."""
    import fitz

    doc = fitz.open()

    # ── Page 1: Cover ──
    page1 = doc.new_page(width=612, height=792)
    page1.insert_text(
        (72, 120),
        "MERIDIAN CAPITAL PARTNERS",
        fontsize=24,
        fontname="helv",
        color=(0.1, 0.2, 0.4),
    )
    page1.insert_text(
        (72, 160),
        "Global Opportunities Fund IX",
        fontsize=18,
        fontname="helv",
        color=(0.3, 0.3, 0.3),
    )
    page1.insert_text(
        (72, 200),
        "Quarterly Investor Update",
        fontsize=14,
        fontname="helv",
        color=(0.4, 0.4, 0.4),
    )
    page1.insert_text(
        (72, 230),
        "Q3 2024  |  Period Ending September 30, 2024",
        fontsize=12,
        fontname="helv",
        color=(0.5, 0.5, 0.5),
    )
    page1.insert_text(
        (72, 300),
        "CONFIDENTIAL — For Authorized Investors Only",
        fontsize=10,
        fontname="helv",
        color=(0.7, 0.1, 0.1),
    )

    # ── Page 2: Executive Summary ──
    page2 = doc.new_page(width=612, height=792)
    page2.insert_text(
        (72, 72),
        "EXECUTIVE SUMMARY",
        fontsize=16,
        fontname="helv",
        color=(0.1, 0.2, 0.4),
    )

    exec_summary = """
Dear Limited Partners,

We are pleased to present the Q3 2024 quarterly update for Global Opportunities
Fund IX. The fund continued to demonstrate strong performance during the quarter,
delivering a net return of 8.7% and bringing the year-to-date return to 22.3%.

Key Highlights:
- Net Asset Value (NAV) per share: $142.57 (up from $131.12 in Q2 2024)
- Total Fund AUM: $3.2 billion
- New investments deployed: $487 million across 6 new portfolio companies
- Realized exits: 2 portfolio companies generating 2.8x aggregate MOIC
- Fund-level IRR since inception: 18.4% net

The macroeconomic environment presented both challenges and opportunities during
the quarter. Rising interest rates created valuation pressure in certain sectors,
while our focus on technology-enabled services and healthcare infrastructure
allowed us to capitalize on secular growth trends.

Our investment team evaluated over 200 opportunities during the quarter and
selected 6 that met our rigorous underwriting criteria. Notable new investments
include a leading AI-powered supply chain optimization platform ($95 million)
and a specialty pharmaceutical company focused on rare diseases ($78 million).
    """.strip()

    # Insert text block
    rect = fitz.Rect(72, 100, 540, 700)
    page2.insert_textbox(rect, exec_summary, fontsize=10, fontname="helv")

    # ── Page 3: Portfolio Performance ──
    page3 = doc.new_page(width=612, height=792)
    page3.insert_text(
        (72, 72),
        "PORTFOLIO PERFORMANCE",
        fontsize=16,
        fontname="helv",
        color=(0.1, 0.2, 0.4),
    )

    performance_text = """
Portfolio Summary (as of September 30, 2024)

Total Commitments:         $4.0 billion
Capital Called:            $3.4 billion (85.0%)
Capital Distributed:       $1.8 billion
Remaining Fair Value:      $3.2 billion
Total Value (DPI + RVPI):  $5.0 billion
Net TVPI:                  1.47x
Net DPI:                   0.53x
Net IRR:                   18.4%

Sector Allocation:
- Technology & Software:      34% ($1,088M)
- Healthcare & Life Sciences: 22% ($704M)
- Financial Services:         18% ($576M)
- Industrial & Infrastructure: 14% ($448M)
- Consumer & Retail:          12% ($384M)

Geographic Allocation:
- North America:    72%
- Europe:           18%
- Asia-Pacific:     10%

Top 5 Holdings by Fair Value:
1. TechCorp Solutions    - $420M (Enterprise SaaS)      - 3.2x MOIC
2. MedBridge Health      - $340M (Healthcare IT)         - 2.7x MOIC
3. FinanceAI Corp        - $285M (AI/ML for Banking)     - 2.1x MOIC
4. GreenPower Industries - $240M (Renewable Energy)      - 1.8x MOIC
5. DataStream Analytics  - $195M (Data Infrastructure)   - 1.5x MOIC
    """.strip()

    rect3 = fitz.Rect(72, 100, 540, 700)
    page3.insert_textbox(rect3, performance_text, fontsize=10, fontname="helv")

    # ── Page 4: Market Outlook ──
    page4 = doc.new_page(width=612, height=792)
    page4.insert_text(
        (72, 72),
        "MARKET OUTLOOK & STRATEGY",
        fontsize=16,
        fontname="helv",
        color=(0.1, 0.2, 0.4),
    )

    outlook_text = """
Market Environment

The private equity market in Q3 2024 reflected a cautiously optimistic environment.
Deal volume increased 15% quarter-over-quarter, though valuations remained below
the peaks seen in 2021-2022. We view this as a healthy normalization that creates
attractive entry points for disciplined buyers.

Key themes we are monitoring:

1. AI & Automation: Enterprise AI adoption is accelerating, with companies
   increasingly willing to pay premium valuations for AI-native solutions.
   Our portfolio company FinanceAI Corp saw revenue growth of 45% YoY as
   banks accelerated their AI transformation programs.

2. Healthcare Resilience: Healthcare services and infrastructure continue
   to benefit from demographic tailwinds and the shift toward value-based care.
   MedBridge Health expanded its hospital network by 3 facilities in Q3.

3. Energy Transition: Despite political uncertainty, the economic case for
   renewable energy continues to strengthen. GreenPower Industries secured
   $180M in new project financing during the quarter.

4. Interest Rate Sensitivity: We are actively monitoring the interest rate
   environment and its impact on leveraged portfolio companies. Our weighted
   average debt-to-EBITDA across the portfolio is 4.2x, well within our
   target range of 3.5x-5.0x.

Investment Pipeline

Our pipeline remains robust with over $2.5 billion in active opportunities
under evaluation. We expect to deploy the remaining $600 million of uncalled
capital over the next 12-18 months, focusing on:

- AI-enabled enterprise software (primary focus)
- Healthcare services consolidation
- Infrastructure and energy transition
- Financial technology and services

We remain committed to our disciplined approach and will not compromise on
quality to accelerate deployment. As always, we welcome the opportunity to
discuss the portfolio with you in further detail.

Sincerely,
James Morrison, Managing Partner
Sarah Chen, Chief Investment Officer
Meridian Capital Partners
    """.strip()

    rect4 = fitz.Rect(72, 100, 540, 750)
    page4.insert_textbox(rect4, outlook_text, fontsize=10, fontname="helv")

    # Save
    doc.save(output_path)
    doc.close()
    print(f"Sample PDF created: {output_path}")


if __name__ == "__main__":
    output = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "sample_docs",
        "meridian_q3_2024_quarterly_report.pdf",
    )
    create_sample_pdf(output)
