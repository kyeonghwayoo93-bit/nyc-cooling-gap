"""Write the business case as an Excel workbook with live formulas."""

from __future__ import annotations

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col
from openpyxl.worksheet.datavalidation import DataValidation

from nyc_cooling import config, options

PATH = config.ROOT / "model" / "bridge_business_case.xlsx"
KEYS = list(options.INPUTS)
LABELS = {"deaths": "Heat deaths a year in scope", "odds": "Odds of death with AC against without",
          "use": "Units run when needed", "additional": "Units going to homes with none",
          "older_deaths": "Heat deaths aged 60+",
          "older_today": "Units to homes with someone 60+, today",
          "older_records": "Units to homes with someone 60+, from records", "unit_cost": "Cost per unit installed",
          "outreach": "Cost to find one household from records"}
FORMATS = {"deaths": "#,##0", "odds": "0.00", "use": "0%", "additional": "0%", "older_deaths": "0%",
           "older_today": "0%", "older_records": "0%",
           "unit_cost": "$#,##0", "outreach": "$#,##0"}
MILLIONS = '$#,##0.0,,"M"'
BLUE, GREEN, BLACK = "0000FF", "008000", "000000"
YELLOW, HEAD, PALE = (PatternFill("solid", fgColor=c) for c in ("FFFF00", "1F3A5F", "EAF1F8"))
LINE = Border(bottom=Side(style="thin", color="C2C2C2"))
FIRST = 6           # first input row
FACT = 17           # first fact row
CASES = ("Your case", *options.SCENARIOS)


def _put(sheet, cell, value, colour=BLACK, fmt=None, bold=False, fill=None, wrap=False, size=10):
    c = sheet[cell]
    c.value = value
    c.font = Font(name="Arial", size=size, bold=bold, color=colour)
    c.alignment = Alignment(wrap_text=wrap, vertical="center")
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    return c


def _head(sheet, row, names, start=1):
    for i, name in enumerate(names):
        c = _put(sheet, f"{col(start + i)}{row}", name, "FFFFFF", bold=True, fill=HEAD, wrap=True)
        text = i == 0 or name in ("Option", "Unit", "Confidence", "Basis", "Meets benchmark?")
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if text else "right")


def _widths(sheet, widths):
    for i, width in enumerate(widths, 1):
        sheet.column_dimensions[col(i)].width = width
    sheet.sheet_view.showGridLines = False


def _title(sheet, title, note):
    _put(sheet, "A1", title, bold=True, size=14)
    _put(sheet, "A2", note, "666666")


def _inputs(book, known):
    s = book.create_sheet("Inputs")
    _title(s, "Inputs", "Change only the yellow cells. Blue = typed value, black = formula, green = from another sheet.")
    _head(s, 5, ["Assumption", "Unit", "Your case", *options.SCENARIOS, "Confidence", "Basis"])
    for i, key in enumerate(KEYS):
        *values, unit, confidence, basis = options.INPUTS[key]
        r = FIRST + i
        _put(s, f"A{r}", LABELS[key])
        _put(s, f"B{r}", unit, wrap=True)
        _put(s, f"C{r}", values[1], BLUE, FORMATS[key], fill=YELLOW)
        for letter, value in zip("DEF", values):
            _put(s, f"{letter}{r}", value, BLUE, FORMATS[key])
        _put(s, f"G{r}", confidence, wrap=True)
        _put(s, f"H{r}", basis, wrap=True)
        s.row_dimensions[r].height = 56
    _put(s, f"A{FACT - 1}", "Facts and policy settings", bold=True)
    facts = [
        ("Homes in New York City", known["homes"], "#,##0", "Census Bureau LACE, 2023"),
        ("Homes without air conditioning", known["homes_without_ac"], "#,##0", "Census Bureau LACE, 2023"),
        ("Householders aged 60+", known["older_householders"], "0.0%", "American Community Survey 2019 to 2023, table B25007"),
        ("Benchmark: value per death avoided", options.BENCHMARK, "$#,##0", "US Department of Transportation, 2025 base year"),
        ("Summer bill credit (option E)", 300, "$#,##0", "Amount the city asked the state for, April 29, 2025"),
        ("First-summer cover, 2026 pattern", known["first_summer"]["closing"], "0.0%",
         "Share of visits after delivery: applications April 15 to June 5, plus 42 days (30 business days)"),
        ("First-summer cover, open to August 31", known["first_summer"]["august"], "0.0%", "Same, applications April 15 to August 31"),
        ("First-summer cover, in place by June 1", known["first_summer"]["june"], "0.0%", "Share of visits on or after June 1, summers 2022 to 2026"),
    ]
    for i, (name, value, fmt, basis) in enumerate(facts):
        r = FACT + i
        _put(s, f"A{r}", name)
        _put(s, f"C{r}", value, BLUE, fmt)
        _put(s, f"H{r}", basis, wrap=True)
        s.row_dimensions[r].height = 28
    _widths(s, [38, 24, 14, 13, 13, 13, 13, 78])
    s.freeze_panes = "C6"
    shares = DataValidation(type="decimal", operator="between", formula1="0", formula2="1", showErrorMessage=True,
                            error="Enter a share between 0% and 100%.")
    s.add_data_validation(shares)
    shares.add(f"C{FIRST + 1}:C{FIRST + 6}")


def _plan(book, known):
    s = book.create_sheet("Options")
    _title(s, "Options", "Units delivered in New York City each year. Change the yellow cells to test your own plan.")
    _head(s, 5, ["Option", "Units 2027", "Units 2028", "Units 2029", "Units, total", "First-summer cover",
                 "Found from records (1 = yes)", "Bill credit (1 = yes)"])
    cover = {"closing": FACT + 5, "august": FACT + 6, "june": FACT + 7}
    names = [*options.OPTIONS, "E. D, plus a $300 summer bill credit"]
    for i, name in enumerate(names):
        r, credit = 6 + i, int(name.startswith("E."))
        source = list(options.OPTIONS)[-1] if credit else name
        units, _, records = options.plan(source, known)
        _put(s, f"A{r}", name)
        for letter, n in zip("BCD", units):
            if credit:
                _put(s, f"{letter}{r}", f"={letter}{r - 1}", fmt="#,##0;(#,##0);-")
            else:
                _put(s, f"{letter}{r}", n, BLUE, "#,##0;(#,##0);-", fill=YELLOW)
        _put(s, f"E{r}", f"=SUM(B{r}:D{r})", fmt="#,##0")
        _put(s, f"F{r}", f"=Inputs!$C${cover[options.OPTIONS[source][3]]}", GREEN, "0.0%")
        _put(s, f"G{r}", records, BLUE, "0", fill=YELLOW)
        _put(s, f"H{r}", credit, BLUE, "0")
    _put(s, "A13", "2026 level: New York City's share of state deliveries in 2024 (13,138 of 23,104) applied to the 18,500 households the state expected in 2026.", "666666")
    _put(s, "A14", "2024 demand: 21,225 applications from New York City. The city delivered 73,000 units in one summer in 2020, so 42,450 in 2028 has a precedent.", "666666")
    _put(s, "A15", "Finding people from records raises the share of units going to homes with someone 60+ and adds the outreach cost. Both are on the Inputs sheet.", "666666")
    _widths(s, [50, 12, 12, 12, 13, 14, 16, 14])
    return names


ENGINE = ["Case", "Option", *[LABELS[k] for k in KEYS], "Units", "Unit-summers of protection",
          "Deaths a year in homes without AC", "Risk weight of homes reached",
          "Deaths avoided per 1,000 unit-summers", "Program cost", "Deaths avoided", "Cost per death avoided"]


def _engine_row(s, r, case, option_row, input_column, change=None):
    """One case. Columns C to K hold the inputs; L to S calculate."""
    _put(s, f"A{r}", case)
    _put(s, f"B{r}", f"=Options!$A${option_row}", GREEN)
    v = {}
    for i, key in enumerate(KEYS):
        source = change[1] if change and change[0] == key else input_column
        v[key] = f"{col(3 + i)}{r}"
        _put(s, v[key], f"=Inputs!${source}${FIRST + i}", GREEN, FORMATS[key])
    o = f"Options!${{}}${option_row}"
    B, C, D, E, F, records, credit = (o.format(x) for x in "BCDEFGH")
    homes, none, older, amount = (f"Inputs!$C${FACT + i}" for i in (0, 1, 2, 4))
    share = f"IF({records}=1,{v['older_records']},{v['older_today']})"
    formulas = [
        (f"={E}", "#,##0"),
        (f"={B}*({F}+2)+{C}*({F}+1)+{D}*{F}", "#,##0"),
        (f"={v['deaths']}*({none}/{homes})/({none}/{homes}+(1-{none}/{homes})*{v['odds']})", "#,##0.0"),
        (f"={share}*{v['older_deaths']}/{older}+(1-{share})*(1-{v['older_deaths']})/(1-{older})", "0.00"),
        (f"=N{r}/{none}*(1-{v['odds']})*IF({credit}=1,1,{v['use']})*{v['additional']}*O{r}*1000", "0.000"),
        (f"=L{r}*({v['unit_cost']}+{records}*{v['outreach']})+{credit}*{amount}*({B}*3+{C}*2+{D})", "$#,##0"),
        (f"=P{r}*M{r}/1000", "#,##0.0"),
        (f"=IF(R{r}>0,Q{r}/R{r},0)", "$#,##0"),
    ]
    for i, (formula, fmt) in enumerate(formulas):
        _put(s, f"{col(3 + len(KEYS) + i)}{r}", formula, fmt=fmt)


def build(known: dict) -> None:
    book = Workbook()
    summary = book.active
    summary.title = "Summary"
    _inputs(book, known)
    names = _plan(book, known)
    results, tornado, engine = (book.create_sheet(n) for n in ("Scenarios", "Sensitivity", "Engine"))
    _title(engine, "Engine", "One formula pattern for every case. Nothing to edit here.")
    _head(engine, 5, ENGINE)
    engine.row_dimensions[5].height = 58
    columns = dict(zip(CASES, "CDEF"))
    where, r = {}, 6
    for case in CASES:
        for i, name in enumerate(names):
            _engine_row(engine, r, case, 6 + i, columns[case])
            where[case, name] = r
            r += 1
    chosen = 9  # option D on the Options sheet
    moved = [k for k in KEYS if k != "older_today"]  # option D does not use it
    for key in moved:
        for case in ("Cautious", "Favorable"):
            _engine_row(engine, r, f"Central, {LABELS[key].lower()}: {case.lower()}", chosen, "E", (key, columns[case]))
            where[key, case] = r
            r += 1
    _widths(engine, [48, 48, *[13] * len(KEYS), 11, 14, 14, 13, 14, 15, 11, 16])
    engine.freeze_panes = "C6"

    _title(results, "Scenarios", "Cost per heat death avoided. Green = at or below the benchmark, red = above it.")
    _head(results, 5, ["Option", *CASES, "", "Program cost, central", "Deaths avoided, central"])
    for i, name in enumerate(names):
        r = 6 + i
        _put(results, f"A{r}", name)
        for letter, case in zip("BCDE", CASES):
            _put(results, f"{letter}{r}", f"=Engine!$S${where[case, name]}", GREEN, MILLIONS)
        _put(results, f"G{r}", f"=Engine!$Q${where['Central', name]}", GREEN, MILLIONS)
        _put(results, f"H{r}", f"=Engine!$R${where['Central', name]}", GREEN, "#,##0.0")
    _put(results, "A12", "Benchmark")
    _put(results, "B12", f"=Inputs!$C${FACT + 3}", GREEN, MILLIONS)
    good, bad = PatternFill(bgColor="D5F0DA"), PatternFill(bgColor="F8D7D7")
    results.conditional_formatting.add("B6:E10", CellIsRule(operator="lessThanOrEqual", formula=["$B$12"], fill=good))
    results.conditional_formatting.add("B6:E10", CellIsRule(operator="greaterThan", formula=["$B$12"], fill=bad))
    _widths(results, [50, 16, 16, 16, 16, 3, 18, 14])

    _title(tornado, "Sensitivity", "Option D, central case, one input moved at a time.")
    _head(tornado, 5, ["Input", "Cost per death, cautious value", "Cost per death, favorable value", "Swing",
                       "Meets benchmark at the cautious value?"])
    for i, key in enumerate(moved):
        r = 6 + i
        _put(tornado, f"A{r}", LABELS[key])
        _put(tornado, f"B{r}", f"=Engine!$S${where[key, 'Cautious']}", GREEN, MILLIONS)
        _put(tornado, f"C{r}", f"=Engine!$S${where[key, 'Favorable']}", GREEN, MILLIONS)
        _put(tornado, f"D{r}", f"=B{r}-C{r}", fmt=MILLIONS)
        _put(tornado, f"E{r}", f'=IF(B{r}<=Inputs!$C${FACT + 3},"Yes","No")')
    d = where["Central", names[3]]
    _put(tornado, "A15", "Break-even", bold=True)
    _put(tornado, "A16", "Heat deaths a year in scope needed to meet the benchmark")
    _put(tornado, "B16", f"=Engine!$C${d}*Engine!$S${d}/Inputs!$C${FACT + 3}", fmt="#,##0.0")
    _put(tornado, "A17", "Extra cost per extra death avoided: bill credit for every aided home")
    e = where["Central", names[4]]
    _put(tornado, "B17", f"=(Engine!$Q${e}-Engine!$Q${d})/(Engine!$R${e}-Engine!$R${d})", fmt=MILLIONS)
    _put(tornado, "A18", "Same, credit only for homes that limit use because of cost")
    _put(tornado, "B18", f"=B17*(1-Engine!$E${d})", fmt=MILLIONS)
    _widths(tornado, [66, 20, 20, 16, 22])

    s = summary
    _title(s, "Cooling aid in New York City, 2027 to 2029: what each option buys",
           "Built on public data. The basis of every assumption is on the Inputs sheet.")
    _head(s, 4, ["Your case (starts at the central values)", "Units", "Program cost", "Deaths avoided", "Cost per death avoided",
                 "Meets benchmark?"])
    for i, name in enumerate(names):
        r, x = 5 + i, where["Your case", name]
        _put(s, f"A{r}", name)
        for letter, source, fmt in (("B", "L", "#,##0"), ("C", "Q", MILLIONS), ("D", "R", "#,##0.0"), ("E", "S", MILLIONS)):
            _put(s, f"{letter}{r}", f"=Engine!${source}${x}", GREEN, fmt)
        _put(s, f"F{r}", f'=IF(E{r}<=Inputs!$C${FACT + 3},"Yes","No")')
    notes = [
        ("How to use", True),
        ("1. Change yellow cells on Inputs (assumptions) or Options (your own plan). This page updates at once.", False),
        ("2. Scenarios shows the cautious, central and favorable cases side by side. Sensitivity shows which input matters most.", False),
        ("What is left out", True),
        ("Benefits: hospital stays, comfort, and protection after 2029, although units usually last longer. This understates every option, and most of all those that deliver in 2029.", False),
        ("Costs: the household's own electricity, extra load on the grid, and program staff beyond outreach.", False),
        ("Warning", True),
        ("The effect of air conditioning comes from observational studies of heat waves, not from a trial in New York.", False),
        ("In the cautious case no option meets the benchmark. Treat the ranking as firmer than the dollar values.", False),
    ]
    for i, (text, bold) in enumerate(notes):
        _put(s, f"A{12 + i}", text, bold=bold)
    _widths(s, [54, 12, 16, 15, 22, 18])
    for sheet in book:
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
    book.properties.creator = book.properties.lastModifiedBy = "nyc-cooling-gap"
    PATH.parent.mkdir(parents=True, exist_ok=True)
    book.save(PATH)
