import re

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from string import Template

from reports.common import esc, table, cards


# ========================================
# CONFIGURATION
# ========================================

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

SECONDS_PER_DAY = 86400

BLUE = "#153d69"
AMBER = "#b7791f"
RED = "#b42318"
GREEN = "#18734b"


# ========================================
# REPORT GENERATOR
# ========================================

def generate(data, output):

    # ========================================
    # VALIDATE COLLECTION
    # ========================================

    if not isinstance(data, dict):

        raise ValueError(
            "Invalid assessment data."
        )

    m = data.get("metadata", {})

    if not isinstance(m, dict):

        raise ValueError(
            "Invalid assessment metadata."
        )

    if m.get("collection_status") != "success":

        error = data.get("error") or {}

        raise RuntimeError(
            "Report blocked: {} - {}".format(
                error.get("code", "UNKNOWN_ERROR"),
                error.get(
                    "message",
                    "Collection not successful."
                )
            )
        )

    # ========================================
    # VALIDATE REPORT DATA
    # ========================================

    s = data.get("summary")
    d = data.get("details")

    if not isinstance(s, dict):

        raise ValueError(
            "Invalid or missing assessment summary."
        )

    if not isinstance(d, dict):

        raise ValueError(
            "Detailed assessment required. "
            "Run maintenance.py --detailed."
        )

    # ========================================
    # ENVIRONMENT
    # ========================================

    env = m.get("environment_id")

    if not isinstance(env, str) or not env.strip():

        raise ValueError(
            "Invalid environment identifier."
        )

    env = env.strip()

    env_slug = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        env
    ).strip("_-")

    if not env_slug:

        raise ValueError(
            "Invalid environment filename."
        )

    # ========================================
    # COLLECTION DATE
    # ========================================

    stamp = datetime.fromisoformat(
        m["collected_at"].replace("Z", "+00:00")
    )

    if stamp.tzinfo is None:

        raise ValueError(
            "Collection timestamp must include timezone."
        )

    stamp = stamp.astimezone(timezone.utc)

    now = stamp.timestamp()

    year, week_number, _ = stamp.isocalendar()

    week = "{:04d}-W{:02d}".format(
        year,
        week_number
    )

    # ========================================
    # INVENTORY
    # ========================================

    hosts = d.get("hosts_in_blackout")
    configs = d.get("maintenance_configurations")

    if not isinstance(hosts, list):

        raise ValueError(
            "Invalid blackout host inventory."
        )

    if not isinstance(configs, list):

        raise ValueError(
            "Invalid maintenance inventory."
        )

    index = {
        str(x["maintenanceid"]): x
        for x in configs
    }

    hostids = {
        str(h["hostid"])
        for h in hosts
    }

    if len(index) != len(configs):

        raise ValueError(
            "Duplicate maintenance configurations."
        )

    if len(hostids) != len(hosts):

        raise ValueError(
            "Duplicate hosts in blackout inventory."
        )

    if len(hosts) != s["hosts_in_blackout"]:

        raise ValueError(
            "Blackout inventory differs from summary."
        )

    counts = Counter(
        str(h["maintenanceid"])
        for h in hosts
    )

    missing = set(counts) - set(index)

    if missing:

        raise ValueError(
            "Missing maintenance references: {}".format(
                ", ".join(sorted(missing))
            )
        )

    # ========================================
    # MAINTENANCE POLICY
    # ========================================

    policy = m.get("policy", {})

    report_days = policy.get("report_days", 7)
    standard_days = policy.get("standard_days", 7)
    exception_days = policy.get("exception_days", 30)
    expiring_days = policy.get("expiring_days", 7)

    if (
        report_days != 7
        or standard_days != 7
        or exception_days != 30
        or expiring_days != 7
    ):

        raise ValueError(
            "Report schema requires 7/30 day policy."
        )

    # ========================================
    # BLACKOUT AGE
    # ========================================

    def age(host):

        try:

            start = int(
                host["maintenance_from"]
            )

            if 0 < start <= now:

                return (
                    now - start
                ) / SECONDS_PER_DAY

            return None

        except (
            KeyError,
            ValueError,
            TypeError
        ):

            return None

    def bucket(host):

        value = age(host)

        if value is None:

            return "Unknown"

        if value <= standard_days:

            return "Up to 7 days"

        if value <= exception_days:

            return "Over 7 to 30 days"

        return "Over 30 days"

    ages = Counter(
        bucket(host)
        for host in hosts
    )

    # ========================================
    # DATE FORMAT
    # ========================================

    def date(value):

        return datetime.fromtimestamp(
            int(value),
            timezone.utc
        ).strftime(
            "%Y-%m-%d %H:%M UTC"
        )

    # ========================================
    # HTML SECTION
    # ========================================

    def section(title, body):

        return (
            '<h2 style="font-size:17px;'
            'color:#153d69">'
            '{}'
            '</h2>'
            '{}'
        ).format(
            esc(title),
            body
        )

    # ========================================
    # HTML TEMPLATE
    # ========================================

    def page(body, interactive=False):

        template_name = (
            "maintenance_dashboard.html"
            if interactive
            else "maintenance_email.html"
        )

        template_path = (
            TEMPLATE_DIR / template_name
        )

        template = Template(
            template_path.read_text(
                encoding="utf-8-sig"
            )
        )

        return template.substitute(
            environment=esc(env),
            version=esc(m.get("zabbix_version")),
            week=week,
            timestamp=esc(stamp.isoformat()),
            body=body
        )

    # ========================================
    # MONITORING OVERVIEW
    # ========================================

    ratio = s.get("blackout_ratio")

    ratio_label = (
        "{:.2f}%".format(ratio)
        if ratio is not None
        else "N/A"
    )

    overview = section(
        "01 / Monitoring Overview",
        cards([
            (
                "Monitored hosts",
                s["monitored_hosts"],
                BLUE
            ),
            (
                "Hosts in blackout",
                len(hosts),
                AMBER
            ),
            (
                "Blackout ratio",
                ratio_label,
                AMBER
            )
        ])
    )

    # ========================================
    # BLACKOUT AGE OVERVIEW
    # ========================================

    overview += section(
        "02 / Blackout Age",
        cards([
            (
                "Up to 7 days",
                ages["Up to 7 days"],
                GREEN
            ),
            (
                "Over 7 to 30 days",
                ages["Over 7 to 30 days"],
                AMBER
            ),
            (
                "Over 30 days",
                ages["Over 30 days"],
                RED
            )
        ])
    )

    if ages["Unknown"]:

        overview += (
            '<p style="font-size:12px;color:#64748b">'
            'Hosts with unknown blackout age: {}'
            '</p>'
        ).format(
            ages["Unknown"]
        )

    # ========================================
    # MAINTENANCE POLICY OVERVIEW
    # ========================================

    classifications = [
        (
            "Standard",
            "standard_configurations"
        ),
        (
            "Exception",
            "exception_configurations"
        ),
        (
            "Extended",
            "extended_configurations"
        ),
        (
            "Recurring",
            "recurring_configurations"
        ),
        (
            "Unknown policy",
            "unknown_policy_configurations"
        ),
        (
            "Requires review",
            "policy_review_configurations"
        )
    ]

    overview += section(
        "03 / Maintenance Policy",
        table(
            ["Classification", "Total"],
            [
                (label, s[key])
                for label, key in classifications
            ]
        )
    )

    # ========================================
    # WEEKLY ACTIVITY
    # ========================================

    overview += section(
        "04 / Weekly Activity",
        cards([
            (
                "Expired - last 7 days",
                s["expired_last_7_days"],
                BLUE
            ),
            (
                "Expiring - next 7 days",
                s["expiring_next_7_days"],
                AMBER
            ),
            (
                "Future configurations",
                s["future_configurations"],
                BLUE
            )
        ])
    )

    # ========================================
    # OUTPUT FILES
    # ========================================

    stem = "{}_Maintenance_{}".format(
        env_slug,
        week
    )

    output = Path(output)

    email = output / (
        stem + "_email.html"
    )

    attachment = output / (
        stem + ".html"
    )

    # ========================================
    # WEEKLY INVENTORY FILTER
    # ========================================

    cutoff = (
        now - report_days * SECONDS_PER_DAY
    )

    relevant = [
        x
        for x in configs
        if (
            int(x["active_till"]) >= cutoff
            or str(x["maintenanceid"]) in counts
        )
    ]

    # ========================================
    # MAINTENANCE STATUS
    # ========================================

    def state(config):

        if int(config["active_till"]) <= now:

            return "Expired"

        if int(config["active_since"]) > now:

            return "Future"

        return "Valid"

    # ========================================
    # MAINTENANCE INVENTORY
    # ========================================

    rows = []

    for x in sorted(
        relevant,
        key=lambda x: (
            -counts[str(x["maintenanceid"])],
            x["name"]
        )
    ):

        maintenanceid = str(
            x["maintenanceid"]
        )

        groups = ", ".join(
            g.get("name", "")
            for g in x.get("hostgroups", [])
        )

        rows.append([
            x["name"],
            state(x),
            x.get("policy", "unknown"),
            counts[maintenanceid],
            len(x.get("hosts", [])),
            groups,
            date(x["active_since"]),
            date(x["active_till"]),
            x.get(
                "authorization_status",
                "unverified"
            ),
            x.get("description", "")
        ])

    # ========================================
    # DIRECT HOST INDEX
    # ========================================

    direct_hosts = {
        str(x["maintenanceid"]): {
            str(h["hostid"]): h
            for h in x.get("hosts", [])
        }
        for x in configs
    }

    # ========================================
    # BLACKOUT HOST INVENTORY
    # ========================================

    hostrows = []

    for h in sorted(
        hosts,
        key=lambda h: (
            age(h)
            if age(h) is not None
            else -1
        ),
        reverse=True
    ):

        maintenanceid = str(
            h["maintenanceid"]
        )

        x = index[maintenanceid]

        info = direct_hosts[
            maintenanceid
        ].get(
            str(h["hostid"]),
            {}
        )

        hostname = (
            h.get("host")
            or h.get("name")
            or info.get("host")
            or info.get("name")
            or "Not resolved"
        )

        collection_mode = {
            "0": "With data collection",
            "1": "Without data collection"
        }.get(
            str(h.get("maintenance_type")),
            "Unknown"
        )

        blackout_age = age(h)

        hostrows.append([
            h["hostid"],
            hostname,
            x["name"],
            bucket(h),
            (
                round(blackout_age, 2)
                if blackout_age is not None
                else "Unknown"
            ),
            collection_mode
        ])

    # ========================================
    # INVENTORY TABLES
    # ========================================

    def pagination(prefix):

        return f"""
        <div class="inventory-pagination">

            <span id="{prefix}-page-info"></span>

            <div class="pagination-controls">

                <button type="button"
                    id="{prefix}-first"
                    title="First page">
                    &laquo;
                </button>

                <button type="button"
                    id="{prefix}-prev"
                    title="Previous page">
                    &lsaquo;
                </button>

                <span
                    id="{prefix}-page-number"
                    class="pagination-number">
                </span>

                <button type="button"
                    id="{prefix}-next"
                    title="Next page">
                    &rsaquo;
                </button>

                <button type="button"
                    id="{prefix}-last"
                    title="Last page">
                    &raquo;
                </button>

            </div>

        </div>
        """

    pagination_css = """
    <style>

        .inventory-pagination {
            display:flex;
            align-items:center;
            justify-content:space-between;
            flex-wrap:wrap;
            gap:12px;
            padding:12px 4px;
            border-top:1px solid #dce5ef;
            margin-bottom:20px;
            font-size:12px;
            color:#48617e;
        }

        .pagination-controls {
            display:flex;
            align-items:center;
            gap:6px;
        }

        .pagination-number {
            min-width:70px;
            text-align:center;
            font-weight:bold;
            color:#153d69;
        }

        .pagination-controls button {
            background:#f1f6fc;
            color:#153d69;
            border:1px solid #dce5ef;
            border-radius:4px;
            min-width:32px;
            height:30px;
            cursor:pointer;
            font-weight:bold;
        }

        .pagination-controls button:hover:not(:disabled) {
            background:#153d69;
            color:#ffffff;
        }

        .pagination-controls button:disabled {
            opacity:0.35;
            cursor:default;
        }

        #inventory tr[hidden] {
            display:none !important;
        }

    </style>
    """

    # ========================================
    # MAINTENANCE INVENTORY
    # ========================================

    detail = pagination_css

    detail += section(
        "05 / Maintenance Inventory",

        '<div id="maintenance-inventory">'

        + table(
            [
                "Maintenance",
                "Validity status",
                "Policy",
                "Active hosts",
                "Direct hosts",
                "Groups",
                "Valid from",
                "Valid until",
                "Authorization",
                "Description"
            ],
            rows
        )

        + pagination("maintenance")

        + "</div>"
    )

    # ========================================
    # BLACKOUT HOST INVENTORY
    # ========================================

    detail += section(
        "06 / Hosts Currently in Blackout",

        '<div id="blackout-inventory">'

        + table(
            [
                "Host ID",
                "Host",
                "Maintenance",
                "Age category",
                "Age (days)",
                "Collection mode"
            ],
            hostrows
        )

        + pagination("blackout")

        + "</div>"
    )

    # ========================================
    # INTERACTIVE SEARCH AND PAGINATION
    # ========================================

    controls = """
    <p>
        <label for="q">Search inventory</label>
        <input
            id="q"
            type="search"
            placeholder="Host, maintenance, policy..."
        >
        <span id="result"></span>
    </p>
    """

    script = """
    <script>

    const PAGE_SIZE = 50;


    // ========================================
    // REUSABLE PAGINATOR
    // ========================================

    function createPaginator(containerId, prefix) {

        const rows = Array.from(
            document.querySelectorAll(
                "#" + containerId + " table tr"
            )
        ).filter(row => row.querySelector("td"));

        let currentPage = 1;

        let filteredRows = [...rows];

        const pageInfo = document.getElementById(
            prefix + "-page-info"
        );

        const pageNumber = document.getElementById(
            prefix + "-page-number"
        );

        const firstButton = document.getElementById(
            prefix + "-first"
        );

        const prevButton = document.getElementById(
            prefix + "-prev"
        );

        const nextButton = document.getElementById(
            prefix + "-next"
        );

        const lastButton = document.getElementById(
            prefix + "-last"
        );


        // ========================================
        // TOTAL PAGES
        // ========================================

        function totalPages() {

            return Math.max(
                1,
                Math.ceil(
                    filteredRows.length / PAGE_SIZE
                )
            );

        }


        // ========================================
        // RENDER PAGE
        // ========================================

        function render() {

            const total = filteredRows.length;

            const pages = totalPages();

            currentPage = Math.max(
                1,
                Math.min(currentPage, pages)
            );

            const start = (
                currentPage - 1
            ) * PAGE_SIZE;

            const end = Math.min(
                start + PAGE_SIZE,
                total
            );

            // Hide all rows

            rows.forEach(row => {
                row.hidden = true;
            });

            // Display current page

            filteredRows
                .slice(start, end)
                .forEach(row => {
                    row.hidden = false;
                });

            // Update record information

            pageInfo.textContent = total === 0

                ? "No matching records"

                : "Showing "
                    + (start + 1)
                    + " - "
                    + end
                    + " of "
                    + total
                    + " records";

            // Update page information

            pageNumber.textContent = total === 0

                ? "0 / 0"

                : currentPage + " / " + pages;

            // Update navigation

            firstButton.disabled = (
                currentPage <= 1
            );

            prevButton.disabled = (
                currentPage <= 1
            );

            nextButton.disabled = (
                currentPage >= pages
            );

            lastButton.disabled = (
                currentPage >= pages
            );

        }


        // ========================================
        // FILTER ROWS
        // ========================================

        function filter(query) {

            query = query.trim().toLowerCase();

            filteredRows = rows.filter(
                row => row.textContent
                    .toLowerCase()
                    .includes(query)
            );

            currentPage = 1;

            render();

            return filteredRows.length;

        }


        // ========================================
        // NAVIGATION EVENTS
        // ========================================

        firstButton.addEventListener(
            "click",
            () => {

                currentPage = 1;

                render();

            }
        );

        prevButton.addEventListener(
            "click",
            () => {

                currentPage--;

                render();

            }
        );

        nextButton.addEventListener(
            "click",
            () => {

                currentPage++;

                render();

            }
        );

        lastButton.addEventListener(
            "click",
            () => {

                currentPage = totalPages();

                render();

            }
        );


        // ========================================
        // PUBLIC INTERFACE
        // ========================================

        render();

        return {
            filter: filter
        };

    }


    // ========================================
    // MAINTENANCE PAGINATOR
    // ========================================

    const maintenancePaginator = createPaginator(
        "maintenance-inventory",
        "maintenance"
    );


    // ========================================
    // BLACKOUT PAGINATOR
    // ========================================

    const blackoutPaginator = createPaginator(
        "blackout-inventory",
        "blackout"
    );


    // ========================================
    // GLOBAL SEARCH
    // ========================================

    const q = document.getElementById("q");

    function filterInventory() {

        const query = q.value;

        const maintenanceCount =
            maintenancePaginator.filter(query);

        const blackoutCount =
            blackoutPaginator.filter(query);

        document.getElementById(
            "result"
        ).textContent =

            " | Maintenance: "
            + maintenanceCount

            + " | Blackout hosts: "
            + blackoutCount;

    }


    // ========================================
    // INITIALIZATION
    // ========================================

    q.addEventListener(
        "input",
        filterInventory
    );

    filterInventory();

    </script>
    """

    # ========================================
    # REPORT NOTES
    # ========================================

    notes = """
    <p style="font-size:12px;color:#64748b">
        Valid does not mean currently active.
        Direct hosts exclude group membership.
        Authorization is not verified.
        Blackout age is based on maintenance_from
        at collection time.
        All timestamps are UTC.
    </p>
    """

    # ========================================
    # RENDER REPORTS
    # ========================================

    email_html = page(
        overview
        + "<p>Detailed inventory: "
        + esc(attachment.name)
        + "</p>"
    )

    attachment_html = page(
        overview
        + controls
        + '<div id="inventory">'
        + detail
        + "</div>"
        + notes
        + script,
        interactive=True
    )

    # ========================================
    # SAVE REPORTS
    # ========================================

    output.mkdir(
        parents=True,
        exist_ok=True
    )

    email.write_text(
        email_html,
        encoding="utf-8"
    )

    attachment.write_text(
        attachment_html,
        encoding="utf-8"
    )

    return email, attachment