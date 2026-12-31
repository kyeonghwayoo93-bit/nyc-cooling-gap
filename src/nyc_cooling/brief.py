"""Step 5: the two-page brief for decision makers. Every result in it is read from results/."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.dates as mdates
import pandas as pd
from matplotlib import font_manager
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from nyc_cooling import config, database, style

PATH = config.ROOT / "brief" / "executive_brief.pdf"
CHART = config.CACHE / "brief_two_calendars.png"
WIDTH = letter[0] - 1.3 * inch
PROVENANCE = ("This project builds on my master's final project (Hult International Business School, 2025, team of "
              "five). The question, data pipeline, analysis and recommendations are my own independent extension.")


def _fonts() -> tuple[str, str]:
    """Segoe UI where it is installed, otherwise the PDF standard font."""
    found = {Path(f).name.lower(): f for f in font_manager.findSystemFonts()}
    if {"segoeui.ttf", "seguisb.ttf"} <= found.keys():
        pdfmetrics.registerFont(TTFont("Body", found["segoeui.ttf"]))
        pdfmetrics.registerFont(TTFont("Strong", found["seguisb.ttf"]))
        pdfmetrics.registerFontFamily("Body", normal="Body", bold="Strong", italic="Body", boldItalic="Strong")
        return "Body", "Strong"
    return "Helvetica", "Helvetica-Bold"


def draw_calendar() -> None:
    """A shorter version of the two-calendars chart, drawn at print size."""
    with database.connect() as connection:
        daily = connection.sql("select * from mart_daily where aid_closed_on is not null order by day").df()
    share = pd.read_csv(config.RESULTS / "gap" / "protection_gap.csv").set_index("summer").share_after_aid_closed
    figure, blank = style.new_figure("", "", width=WIDTH / inch, height=4.4)
    blank.remove()
    summers = sorted(daily.summer.unique())
    grid = figure.add_gridspec(len(summers), 1, left=0.045, right=0.80, top=0.915, bottom=0.05, hspace=0.28)
    top = daily.visits.max() * 1.04
    for row, summer in enumerate(summers):
        axis = figure.add_subplot(grid[row])
        d = daily[daily.summer == summer]
        x = pd.to_datetime("2026-" + d.day.dt.strftime("%m-%d"))
        for state, colour in ((True, style.BLUE), (False, style.ORANGE)):
            m = (d.aid_open == state).to_numpy()
            axis.bar(x[m], d.visits[m], width=0.82, color=colour, linewidth=0)
        closed = pd.Timestamp("2026-" + d.aid_closed_on.iloc[0].strftime("%m-%d")) + pd.Timedelta(hours=12)
        axis.axvline(closed, color=style.MUTED, linewidth=1.2, dashes=(4, 2.7))
        axis.annotate(f"closed {closed:%B} {closed.day}", (closed, 112), xytext=(-5, 0),
                      textcoords="offset points", ha="right", va="center", fontsize=8, color=style.MUTED)
        axis.set_xlim(pd.Timestamp("2026-04-30 12:00"), pd.Timestamp("2026-09-30 12:00"))
        axis.set_ylim(0, top)
        axis.set_yticks([0, 75, 150])
        axis.grid(axis="y", color=style.GRID, linewidth=0.7)
        axis.set_axisbelow(True)
        for side in ("top", "right", "left"):
            axis.spines[side].set_visible(False)
        axis.spines["bottom"].set_color(style.AXIS)
        axis.tick_params(length=0, labelsize=8)
        axis.xaxis.set_major_locator(mdates.MonthLocator())
        axis.xaxis.set_major_formatter(mdates.DateFormatter("%b" if row == len(summers) - 1 else ""))
        for tick in axis.get_xticklabels():
            tick.set_ha("left")
        axis.text(1.03, 0.42, str(summer), transform=axis.transAxes, fontsize=10, va="center", color=style.MUTED)
        axis.text(1.255, 0.42, f"{share[str(summer)]:.0%}", transform=axis.transAxes, fontsize=15,
                  fontweight="semibold", va="center", ha="right")
    for x, colour, text in ((0.0, style.BLUE, "Aid open"), (0.115, style.ORANGE, "Aid closed")):
        figure.text(x, 0.965, "■", color=colour, fontsize=10.5, va="center")
        figure.text(x + 0.022, 0.965, text, fontsize=8.5, va="center")
    figure.text(0.99, 0.965, "Visits after closing", fontsize=8.5, va="center", ha="right", color=style.MUTED)
    CHART.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(CHART, dpi=260, facecolor=style.SURFACE, metadata={"Software": None})
    style.plt.close(figure)


def _money(value: float) -> str:
    return f"${value / 1e6:.1f}M" if value < 2e7 else f"${value / 1e6:.0f}M"


def same_budget(s: dict) -> dict:
    """The recommended plan shrunk to the 2026 budget. The model is linear in units."""
    return {"deaths_avoided": s["cost_A"] / s["cost_per_death_D"],
            "more_than_today": s["cost_per_death_A"] / s["cost_per_death_D"] - 1}


def build() -> None:
    body, strong = _fonts()
    draw_calendar()
    g = json.loads((config.RESULTS / "gap" / "summary.json").read_text(encoding="utf-8"))
    s = json.loads((config.RESULTS / "options" / "summary.json").read_text(encoding="utf-8"))
    options = pd.read_csv(config.RESULTS / "options" / "options.csv")
    equal = same_budget(s)

    ink, muted = colors.HexColor(style.INK), colors.HexColor(style.MUTED)
    rule, tint = colors.HexColor(style.AXIS), colors.HexColor("#eef5fd")

    def look(name, size, lead, font=body, color=ink, before=0, after=0):
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=lead, textColor=color,
                              spaceBefore=before, spaceAfter=after)

    title = look("title", 18.5, 23, strong, after=5)
    heading = look("heading", 11.5, 15, strong, before=9, after=3)
    text = look("text", 9.6, 13.2, after=4)
    small = look("small", 8.2, 11, color=muted)
    cell, head = look("cell", 8.8, 11.6), look("head", 8.4, 11, strong, muted)
    right = ParagraphStyle("right", parent=cell, alignment=2)
    head_right = ParagraphStyle("head_right", parent=head, alignment=2)

    def table(header, rows, widths, numeric=(), highlight=None):
        data = [[Paragraph(h, head_right if i in numeric else head) for i, h in enumerate(header)]]
        data += [[Paragraph(f"<b>{v}</b>" if highlight == n else v, right if i in numeric else cell)
                  for i, v in enumerate(r)] for n, r in enumerate(rows)]
        made = Table(data, colWidths=[w * inch for w in widths], hAlign="LEFT")
        look_ = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 0.8, rule),
                 ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.HexColor(style.GRID)),
                 ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
                 ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
        if highlight is not None:
            look_.append(("BACKGROUND", (0, highlight + 1), (-1, highlight + 1), tint))
        made.setStyle(TableStyle(look_))
        return made

    recommendation = Table([[[
        Paragraph("Recommendation", ParagraphStyle("r", parent=heading, spaceBefore=0)),
        Paragraph("Find older people without cooling through existing benefit records, have units running by "
                  "<b>June 1</b>, and put the money into 2027 and 2028 instead of spreading it over three summers. "
                  f"The full plan costs <b>${s['cost_D'] / 1e6:.0f} million</b> and avoids about "
                  f"<b>{s['deaths_avoided_D']:.0f} deaths</b> in the central case, against "
                  f"{s['deaths_avoided_A']:.0f} deaths for ${s['cost_A'] / 1e6:.0f} million at the 2026 level.", text),
        Paragraph(f"If no new money is found, the same approach at the 2026 budget would still avoid about "
                  f"{equal['deaths_avoided']:.1f} deaths, {equal['more_than_today']:.0%} more than today's approach through 2029.",
                  ParagraphStyle("t", parent=text, spaceAfter=0)),
    ]]], colWidths=[WIDTH])
    recommendation.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), tint), ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11), ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]))

    chart = Image(str(CHART), width=WIDTH, height=4.4 * inch)
    chart.hAlign = "LEFT"
    page_one = [
        Paragraph("New York's cooling aid closes before most of the harm. Three summers are left to fix that.", title),
        Paragraph("<b>The decision.</b> Landlords must provide cooling on request from June 2030. Until then, how "
                  "should the state and city spend cooling aid in 2027, 2028 and 2029?", text),
        Spacer(1, 4), recommendation,
        Paragraph(f"{g['share_after_closing']:.0%} of heat-related emergency visits came after aid had closed", heading),
        Paragraph("Heat-related emergency visits per day in New York City, by whether the main cooling aid program "
                  "(HEAP) was open", small),
        Spacer(1, 3), chart,
        Paragraph("What the data says", heading),
        Paragraph(f"<b>Early heat counts more.</b> The first five days at 90 °F or above bring {g['early_rate_ratio']:.1f} "
                  "times the visits of later days at the same temperature. A unit requested in a heat wave arrives "
                  "after it.", text),
        Paragraph(f"<b>A risk map misses half the homes.</b> {g['missed_outside_high_risk']:.0%} of homes without air "
                  "conditioning are outside the city's two highest-risk levels. Benefit records can point to "
                  "people directly.", text),
        Paragraph(f"<b>The 2030 law will not finish the job.</b> The city expects {g['law_opt_in'] / 1000:.0f},000 of "
                  f"{g['renters_without_ac'] / 1000:.0f},000 renter households without cooling to ask for it. About "
                  f"{g['law_left_without'] / 1000:.0f},000 would remain without.", text),
        Paragraph(PROVENANCE, small),
    ]

    labels = {"A": "A. Stay at the 2026 level", "B": "B. Fund 2024 demand, open to August 31",
              "C": "C. B, found from records, by June 1",
              "D": "D. C, with 2029 units moved to 2028", "E": "E. D, plus a $300 summer bill credit"}
    rows = []
    for letter_, label in labels.items():
        o = options[options.option.str.startswith(letter_ + ".")].set_index("scenario")
        c = o.loc["Central"]
        rows.append([label, f"{c.units:,.0f}", f"${c.cost / 1e6:.1f}M", f"{c.deaths_avoided:.1f}",
                     f"${c.cost_per_death / 1e6:.1f}M",
                     f"{_money(o.cost_per_death['Favorable'])} to {_money(o.cost_per_death['Cautious'])}"])
    page_two = [
        Paragraph("Through 2029, option D gives the most protection per dollar in all three scenarios",
                  ParagraphStyle("h2", parent=heading, spaceBefore=0)),
        table(["Option, summers 2027 to 2029, New York City", "Units", "Cost", "Deaths avoided", "Cost per death avoided",
               "Range, favorable to cautious"], rows, [2.75, 0.65, 0.7, 0.85, 1.0, 1.25], range(1, 6), 3),
        Spacer(1, 4),
        Paragraph("All columns except the last show the central case. US agencies treat up to $14.2M per death avoided as worth spending on "
                  "safety. B costs more per death than A because units ordered late miss the heat. D brings protection forward; over a unit's full life, C and D are equal.", small),
        Paragraph("Where the answer changes", heading),
        Paragraph("The ranking is firmer than the dollar values. No public count exists for several inputs, so they are "
                  "estimated from close equivalents, mainly the city's survey of people given a unit in 2020 and a "
                  "randomized trial of outreach to older people.", text),
        table(["If this turns out to be true", "Then"], [
            [f"Air conditioning cuts the odds of death by less than {1 - s['highest_odds_ratio_that_meets_benchmark_D']:.0%} "
             "(central 77%, cautious 40%)", "D misses the $14.2M benchmark"],
            [f"Fewer than {s['lowest_additional_share_that_meets_benchmark_D']:.0%} of units go to homes that had none",
             "D misses the benchmark. Stop and redesign"],
            ["Records find no more older people than today's process",
             f"D costs ${s['D_if_records_find_no_more_older_people'] / 1e6:.1f}M per death avoided and still ranks first"],
            ["Each unit counts for five summers of use, not only to 2029",
             f"C and D tie at ${s['full_life_cost_per_death_D_central'] / 1e6:.1f}M, ahead of A at "
             f"${s['full_life_cost_per_death_A_central'] / 1e6:.1f}M. In the cautious case, A ranks first"],
            ["Every cautious value holds at once",
             f"D costs ${s['cautious_D'] / 1e6:.0f}M per death avoided, narrowly ahead of A. All miss the benchmark"],
        ], [3.6, 3.6]),
        Paragraph("What has to happen, and who decides", heading),
        table(["By", "Action", "Who decides"], [
            ["February 2027", "Agree data sharing between benefit records and the cooling program",
             "City Department of Social Services; state aid office (OTDA)"],
            ["April 2027", "Set aside units for people found from records, before open applications", "OTDA"],
            ["June 1, 2027", "First 21,225 units running", "City Department of Social Services"],
            ["October 2027", "Go or no-go for 42,450 units in 2028, judged on units running by June 1 and the share "
             "going to homes with none", "OTDA; City Hall"],
            ["March 1, 2028", "Tenant requests open under the new law. Sign up aided renters at the same time",
             "City housing department (HPD)"],
        ], [1.05, 3.85, 2.3]),
        Paragraph("Limits", heading),
        Paragraph(f"The visit data shows a mismatch in timing. It does not show that closing aid caused illness or deaths. "
                  f"Visits are suspected cases and include people who fell ill outdoors. The plan covers about "
                  f"{_units_in_plan(options) / g['homes_without_ac']:.0%} of homes without air conditioning. It needs "
                  f"about ${(s['cost_D'] - s['cost_A']) / 1e6:.0f} million more than the 2026 level, and that money has not been "
                  "identified. Electricity, grid load and program staff are not in the cost.", text),
        Paragraph("Sources", heading),
        Paragraph("NYC Health daily heat-related emergency visits, 2022 to 2026, and heat mortality report 2026. Census "
                  "Bureau estimates of homes without air conditioning, 2023. City impact statement for Local Law 23 of "
                  "2026. State program notices. Air conditioning effect: PubMed 17698676. Benchmark: US Department of "
                  "Transportation, 2025. City 2020 program survey: Lane and others 2023. Outreach trial: Finkelstein and "
                  "Notowidigdo 2018. The full source list, SQL, code and Excel model are in the project repository.", small),
    ]

    def footer(canvas, document):
        canvas.setFont(body, 8)
        canvas.setFillColor(muted)
        canvas.drawString(0.65 * inch, 0.38 * inch, "Not Where, but When: New York's Cooling Gap Before 2030")
        canvas.drawRightString(letter[0] - 0.65 * inch, 0.38 * inch, f"{document.page} of 2")

    PATH.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(
        str(PATH), pagesize=letter, leftMargin=0.65 * inch - 6, rightMargin=0.65 * inch - 6,
        topMargin=0.5 * inch, bottomMargin=0.55 * inch, invariant=1, lang="en-US",
        title="Not Where, but When: New York's Cooling Gap Before 2030",
        author="", subject="Two-page brief for decision makers", creator="",
    ).build([*page_one, PageBreak(), *page_two], onFirstPage=footer, onLaterPages=footer)


def _units_in_plan(options: pd.DataFrame) -> int:
    return int(options[options.option.str.startswith("D.")].units.iloc[0])


if __name__ == "__main__":
    build()
