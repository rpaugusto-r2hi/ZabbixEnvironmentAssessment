import csv
import re

from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from string import Template


# ========================================
# CONFIGURATION
# ========================================

REPORT_TEMPLATES = {
    "simple": "recurrence_simple.html",
    "complete": "recurrence.html"
}

DEFAULT_REPORT_MODE = "simple"

SIMPLE_TOP_LIMIT = 50
COMPLETE_TOP_LIMIT = 20

SEVERITY_COLORS = {
    0: "#64748b",
    1: "#3978b9",
    2: "#b58b00",
    3: "#d97706",
    4: "#c2410c",
    5: "#b42318"
}

# ========================================
# FORMAT HELPERS
# ========================================

def esc(value):

    return escape(
        str(value if value is not None else "—")
    )


def number(value):

    return format(value, ",").replace(",", ".")


def pct(value):

    if value is None:
        return "—"

    return "{:+.2f}%".format(value).replace(".", ",")


def delta(a, b):

    return (a - b) * 100 / b if b else None


def color(value):

    if value is None or value == 0:
        return "#3978b9"

    return (
        "#b42318"
        if value > 0
        else "#18734b"
    )


def hosts(row):

    return ", ".join(
        h.get("hostname")
        or h.get("name")
        or ""
        for h in row.get("hosts", [])
    )


def customer(row):

    customers = {
        t["value"]
        for h in row.get("hosts", [])
        for t in (h.get("tags") or [])
        if t.get("tag", "").lower() == "company"
        and t.get("value")
    }

    return (
        ", ".join(sorted(customers))
        or "UNASSIGNED"
    )


def safe_csv(value):

    if isinstance(value, str):

        if value.lstrip().startswith(
            ("=", "+", "-", "@")
        ):

            return "'" + value

    return value


# ========================================
# HTML TABLE
# ========================================

def table(headers, rows):

    style = (
        "padding:8px;"
        "border-bottom:1px solid #dce5ef;"
        "text-align:left;"
        "vertical-align:top"
    )

    head = "".join(
        '<th style="{};background:#e5eff9">{}</th>'
        .format(style, esc(h))
        for h in headers
    )

    body = "".join(
        "<tr>"
        + "".join(
            '<td style="{}">{}</td>'.format(
                style,
                esc(v)
            )
            for v in row
        )
        + "</tr>"
        for row in rows
    )

    return (
        '<table width="100%" cellspacing="0" '
        'style="font-size:13px;'
        'border-collapse:collapse">'
        "<tr>"
        + head
        + "</tr>"
        + body
        + "</table>"
    )


# ========================================
# METRIC CARD
# ========================================

def card(label, value, detail, c):

    return (
        '<td width="33%" style="padding:5px">'
        '<table role="presentation" width="100%" '
        'cellspacing="0" '
        'style="background:#f1f6fc;'
        'border-top:4px solid {3}">'
        '<tr>'
        '<td style="padding:15px">'
        '<span style="font-size:11px;'
        'color:#48617e;font-weight:bold">'
        '{0}</span><br>'
        '<span style="font-size:30px;'
        'font-weight:bold;color:#163b65">'
        '{1}</span><br>'
        '<span style="font-size:12px;color:{3}">'
        '{2}</span>'
        '</td>'
        '</tr>'
        '</table>'
        '</td>'
    ).format(
        esc(label),
        esc(value),
        esc(detail),
        c
    )


# ========================================
# HTML BAR CHART
# ========================================

def bar(value, maximum, c):

    width = (
        100 * value / maximum
        if maximum
        else 0
    )

    if not width:

        return (
            '<table role="presentation" '
            'width="100%" cellspacing="0">'
            '<tr>'
            '<td bgcolor="#edf2f7" height="18">'
            '&nbsp;</td>'
            '</tr>'
            '</table>'
        )

    rest = (
        '<td width="{:.2f}%" '
        'bgcolor="#edf2f7">&nbsp;</td>'
        .format(100 - width)
        if width < 100
        else ""
    )

    return (
        '<table role="presentation" '
        'width="100%" cellspacing="0">'
        '<tr>'
        '<td width="{:.2f}%" bgcolor="{}" '
        'height="18">&nbsp;</td>'
        '{}'
        '</tr>'
        '</table>'
    ).format(
        width,
        c,
        rest
    )


# ========================================
# CSV REPORT
# ========================================

def generate_csv(rows, csv_path):

    headers = [
        "Rank",
        "Customer",
        "Host",
        "Problem",
        "Severity",
        "Previous Events",
        "Current Events",
        "Difference",
        "Variation (%)",
        "Trend",
        "Current Status",
        "Owner (unresolved)",
        "Problem Record",
        "Action Plan",
        "Due Date"
    ]

    with csv_path.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        writer = csv.writer(
            f,
            delimiter=";"
        )

        writer.writerow(headers)

        for r in rows:

            c = r["comparison"]

            owner = ", ".join(
                t["value"]
                for t in r.get("tags", [])
                if t.get("tag") == "owner"
            )

            current_status = {
                0: "OK",
                1: "PROBLEM"
            }.get(
                r.get("current_value"),
                "UNKNOWN"
            )

            values = [
                r["rank"],
                customer(r),
                hosts(r),
                r["name"],
                r["severity_name"],
                c["previous_occurrences"],
                r["occurrences"],
                c["difference"],
                c["variation_percent"],
                c["trend"],
                current_status,
                owner,
                "",
                "",
                ""
            ]

            writer.writerow([
                safe_csv(v)
                for v in values
            ])


# ========================================
# EXECUTIVE METRICS
# ========================================

def build_metrics(summary, rows):

    s = summary

    cards = []

    definitions = [
        (
            "TOTAL EVENTS",
            "total_events",
            "previous_total_events"
        ),
        (
            "RECURRING TRIGGERS",
            "recurring_triggers",
            "previous_recurring_triggers"
        ),
        (
            "UNIQUE TRIGGERS",
            "unique_triggers",
            "previous_unique_triggers"
        )
    ]

    for label, key, previous in definitions:

        variation = delta(
            s[key],
            s[previous]
        )

        cards.append(
            card(
                label,
                number(s[key]),
                pct(variation)
                + " vs. previous week",
                color(variation)
            )
        )

    share = (
        100 * s["top_events"] / s["total_events"]
        if s["total_events"]
        else 0
    )

    cards.extend([

        card(
            "TOP {} EVENTS".format(len(rows)),
            number(s["top_events"]),
            "{:.2f}% do total".format(
                share
            ).replace(".", ","),
            "#3978b9"
        ),

        card(
            "TOP {} HOSTS".format(len(rows)),
            number(s["top_affected_hosts"]),
            "Ativos no ranking",
            "#3978b9"
        ),

        card(
            "ENRICHMENT",
            "100%" if rows else "N/A",
            "Triggers e hosts do ranking",
            "#18734b"
        )

    ])

    return (
        '<table role="presentation" '
        'width="100%" cellspacing="0">'
        '<tr>'
        + "".join(cards[:3])
        + '</tr><tr>'
        + "".join(cards[3:])
        + '</tr></table>'
    )


# ========================================
# WEEKLY PERFORMANCE
# ========================================

def build_weekly(summary):

    previous = summary["previous_total_events"]

    current = summary["total_events"]

    maximum = max(
        previous,
        current
    )

    definitions = [
        (
            "Semana anterior",
            previous,
            "#94a3b8"
        ),
        (
            "Semana analisada",
            current,
            "#3978b9"
        )
    ]

    return "".join(

        '<p style="font-size:13px;'
        'margin:12px 0 5px">'
        '{} <b>{}</b></p>{}'

        .format(
            label,
            number(value),
            bar(
                value,
                maximum,
                c
            )
        )

        for label, value, c in definitions

    )


# ========================================
# OPERATIONAL INSIGHT
# ========================================

def build_insight(summary):

    previous = summary["previous_total_events"]

    current = summary["total_events"]

    difference = current - previous

    if difference > 0:

        direction = "a mais"

    elif difference < 0:

        direction = "a menos"

    else:

        direction = "de diferença"

    return (
        "{} eventos {}. "
        "Triggers distintos: {} para {}. "
        "A variação de volume não comprova "
        "melhoria ou deterioração operacional."
    ).format(
        number(abs(difference)),
        direction,
        number(summary["previous_unique_triggers"]),
        number(summary["unique_triggers"])
    )


# ========================================
# TRIGGER BEHAVIOR
# ========================================

def build_trends(summary):

    trends = summary["trend"]

    maximum = (
        max(trends.values())
        if trends
        else 0
    )

    definitions = [
        ("new", "New", "#3978b9"),
        ("no_new_events", "No new events", "#18734b"),
        ("increased", "Increased", "#b42318"),
        ("decreased", "Decreased", "#18734b"),
        ("stable", "Stable", "#94a3b8")
    ]

    html = (
        '<table role="presentation" '
        'width="100%" cellspacing="0">'
    )

    for key, label, c in definitions:

        value = trends.get(key, 0)

        html += (
            '<tr>'
            '<td width="30%" '
            'style="padding:6px;font-size:13px">'
            '{}'
            '</td>'
            '<td>{}</td>'
            '<td width="12%" align="right" '
            'style="font-size:13px;padding:6px">'
            '<b>{}</b>'
            '</td>'
            '</tr>'
        ).format(
            label,
            bar(value, maximum, c),
            number(value)
        )

    html += "</table>"

    return html


# ========================================
# PRIORITY RECURRENCES - COMPLETE
# ========================================

def build_priority_complete(priority):

    if not priority:

        return (
            "<p>Nenhum trigger High ou "
            "Disaster no ranking.</p>"
        )

    headers = [
        "HOST / PROBLEM",
        "SEVERITY",
        "PREVIOUS",
        "CURRENT",
        "TREND"
    ]

    html = (
        '<table width="100%" cellspacing="0" '
        'style="border-collapse:collapse;'
        'font-size:13px">'
        '<tr>'
    )

    html += "".join(
        '<th align="left" '
        'style="background:#e5eff9;padding:9px">'
        + esc(header)
        + "</th>"
        for header in headers
    )

    html += "</tr>"

    for r in priority:

        c = r["comparison"]

        variation = c["variation_percent"]

        label = (
            "NEW"
            if c["trend"] == "new"
            else pct(variation)
        )

        trend_color = (
            "#b42318"
            if c["trend"] == "new"
            else color(variation)
        )

        cells = [

            "<b>"
            + esc(hosts(r))
            + "</b><br>"
            + esc(r["name"]),

            esc(r["severity_name"]),

            number(c["previous_occurrences"]),

            "<b>"
            + number(r["occurrences"])
            + "</b>",

            '<b style="color:{}">{}</b>'
            .format(
                trend_color,
                esc(label)
            )

        ]

        html += (
            "<tr>"
            + "".join(
                '<td valign="top" '
                'style="padding:9px;'
                'border-bottom:1px solid #dce8f6">'
                + cell
                + "</td>"
                for cell in cells
            )
            + "</tr>"
        )

    html += "</table>"

    return html


# ========================================
# PRIORITY RECURRENCES - SIMPLE
# ========================================
def build_priority_simple(rows):

    if not rows:

        return (
            '<p style="padding:15px;color:#64748b">'
            'No recurring triggers found.'
            '</p>'
        )

    headers = [
        "#",
        "CUSTOMER",
        "HOST",
        "PROBLEM",
        "SEVERITY"
    ]

    html = (
        '<table width="100%" cellspacing="0" '
        'cellpadding="0" '
        'style="border-collapse:collapse;'
        'font-size:13px">'
        '<tr>'
    )

    for header in headers:

        html += (
            '<th align="left" '
            'bgcolor="#e5eff9" '
            'style="padding:10px;'
            'color:#153d69;'
            'border-bottom:2px solid #3978b9;'
            'font-size:11px;">'
            '{}'
            '</th>'
        ).format(esc(header))

    html += "</tr>"

    for index, r in enumerate(rows, start=1):

        severity_color = SEVERITY_COLORS.get(
            r.get("severity"),
            "#64748b"
        )

        background = (
            "#ffffff"
            if index % 2
            else "#f8fafc"
        )

        cells = [

            esc(index),
            esc(customer(r)),

            "<b>"
            + esc(hosts(r))
            + "</b>",

            esc(r.get("name")),

            '<b style="color:{}">{}</b>'
            .format(
                severity_color,
                esc(r.get("severity_name"))
            )

        ]

        html += '<tr bgcolor="{}">'.format(
            background
        )

        for cell in cells:

            html += (
                '<td valign="top" '
                'style="padding:10px;'
                'border-bottom:1px solid #dce8f6;">'
                '{}'
                '</td>'
            ).format(cell)

        html += "</tr>"

    html += "</table>"

    return html

# ========================================
# REPORT GENERATOR
# ========================================

def generate(
    data,
    output,
    report_mode=DEFAULT_REPORT_MODE,
    top_limit=None,
    simple_csv=True
):

    # ========================================
    # VALIDATE REPORT MODE
    # ========================================

    if report_mode not in REPORT_TEMPLATES:

        raise ValueError(
            "Invalid report mode: {}".format(
                report_mode
            )
        )

    # ========================================
    # VALIDATE COLLECTION
    # ========================================

    m = data["metadata"]

    if m["collection_status"] != "success":

        raise ValueError(
            "Collection not successful; "
            "report blocked."
        )

    # ========================================
    # REPORT PERIOD
    # ========================================

    s = data["summary"]
    start = datetime.strptime(
        data["period"]["start"][:10],
        "%Y-%m-%d"
    )

    end = datetime.strptime(
        data["period"]["end_exclusive"][:10],
        "%Y-%m-%d"
    ) - timedelta(days=1)

    year, week_number, _ = start.isocalendar()

    week = "{:04d}-W{:02d}".format(
        year,
        week_number
    )

    period = (
        start.strftime("%d/%m/%Y")
        + " a "
        + end.strftime("%d/%m/%Y")
    )

    # ========================================
    # ENVIRONMENT
    # ========================================

    environment = m["environment_id"]

    if not isinstance(environment, str) or not environment.strip():

        raise ValueError(
            "Invalid environment identifier."
        )

    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", environment).strip("_-")
    if not slug:
        raise ValueError("Invalid environment filename.")
    stem = (
        slug
        + "_Recurrence_"
        + week
    )

    # ========================================
    # OUTPUT DIRECTORY
    # ========================================

    output = Path(output)

    output.mkdir(
        parents=True,
        exist_ok=True
    )

    # ========================================
    # REPORT FILES
    # ========================================

    csv_path = output / (
        stem + ".csv"
    )

    html_path = output / (
        "{}_{}.html".format(
            stem,
            report_mode
        )
    )

    # ========================================
    # RANKING
    # ========================================

    all_rows = sorted(
        data["top_triggers"],
        key=lambda r: r["rank"]
    )

    if report_mode == "simple":

        rows = all_rows[:top_limit or SIMPLE_TOP_LIMIT]

    else:

        rows = all_rows[:top_limit or COMPLETE_TOP_LIMIT]

    s = dict(s)
    s["top_events"] = sum(r["occurrences"] for r in rows)
    s["top_affected_hosts"] = len({h["hostid"] for r in rows for h in r.get("hosts", [])})

    priority = [
        r
        for r in rows
        if r.get("severity", 0) >= 4
    ]

    # ========================================
    # TEMPLATE SELECTION
    # ========================================

    template_path = (
        Path(__file__).parent
        / "templates"
        / REPORT_TEMPLATES[report_mode]
    )

    if not template_path.is_file():

        raise FileNotFoundError(
            "Report template not found: {}".format(
                template_path
            )
        )

    template = Template(
        template_path.read_text(
            encoding="utf-8"
        )
    )

    # ========================================
    # COMMON REPORT CONTENT
    # ========================================

    content = {

        "environment": esc(environment),

        "week": week,

        "version": esc(
            m.get("zabbix_version")
        ),

        "period": period,

        "limit": len(rows),

        "attachment": esc(csv_path.name),

        "year": year,

        "report_mode": report_mode

    }

    # ========================================
    # SIMPLE REPORT
    # ========================================

    if report_mode == "simple":
        content.update({
            "metrics": "",
            "weekly": "",
            "insight": "",
            "trends": "",
            "priority": build_priority_simple(rows)
        })

    # ========================================
    # COMPLETE REPORT
    # ========================================

    else:

        content.update({

            "metrics": build_metrics(
                s,
                rows
            ),

            "weekly": build_weekly(s),

            "insight": esc(
                build_insight(s)
            ),

            "trends": build_trends(s),

            "priority": build_priority_complete(
                priority
            )

        })

    # ========================================
    # GENERATE HTML CONTENT
    # ========================================

    html = template.substitute(content)

    # ========================================
    # GENERATE CSV
    # ========================================

    if report_mode == "complete" or simple_csv:
        generate_csv(rows, csv_path)
    else:
        csv_path = None

    # ========================================
    # SAVE HTML
    # ========================================

    html_path.write_text(
        html,
        encoding="utf-8"
    )

    return html_path, csv_path