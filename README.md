# Zabbix Environment Assessment

![Version](https://img.shields.io/badge/version-2.0.0--alpha.4-blue)
![Python](https://img.shields.io/badge/Python-3.x-blue)
![Zabbix](https://img.shields.io/badge/Zabbix-6.0%20%7C%207.0-red)
![Status](https://img.shields.io/badge/status-active%20development-orange)

Independent Zabbix assessment and monitoring governance toolkit.

Designed to improve operational visibility, monitoring governance,
problem management and infrastructure reliability through automated
data collection and reporting.

**CLI First · Web Optional · API Ready**

---

## Overview

Zabbix Environment Assessment collects and consolidates information
through the native Zabbix API.

Each deployment is dedicated to a single Zabbix instance.

The project does not require direct database access, additional
monitoring agents or modifications to monitored hosts.

All assessments can be executed independently of a web application.

## Features

| Module | Description | Status |
|---|---|---|
| Environment | Monitoring platform inventory | Validated |
| Maintenance | Maintenance and blackout governance | Implemented |
| Recurrence | Recurring trigger analysis | Integration in progress |
| Migration | Upgrade readiness assessment | Available |
| Reporting | Executive and operational HTML reports | Implemented |
| Email | Automated SMTP distribution | Under validation |
| Web Application | Flask interface and REST API | Planned |

## Architecture

```mermaid
flowchart TD
    CLI[main.py] --> ENV[Environment]
    CLI --> MNT[Maintenance]
    CLI --> REC[Recurrence]
    CLI --> MIG[Migration]

    ENV --> API[Zabbix Service]
    MNT --> API
    REC --> API
    MIG --> API

    API --> ZBX[Zabbix API]

    ENV --> JSON[Structured JSON]
    MNT --> JSON
    REC --> JSON
    MIG --> JSON

    JSON --> MASTER[Zabbix Master Item]
    MASTER --> GRAFANA[Grafana Dashboards]

    MNT --> REP[Report Service]
    REP --> HTML[HTML Reports]
    REP --> EMAIL[Email Service]
    EMAIL --> SMTP[SMTP Relay]
```

## Project Structure

```text
ZabbixEnvironmentAssessment/
├── main.py
├── environment.py
├── maintenance.py
├── recurrence.py
├── migration.py
├── recurrence_email.py
├── recurrence_report.py
│
├── collectors/
│   ├── environment.py
│   ├── maintenance/
│   ├── recurrence/
│   └── migration/
│
├── modules/
│   ├── config_service.py
│   ├── zabbix_service.py
│   ├── email_service.py
│   ├── recipient_service.py
│   ├── report_service.py
│   └── exceptions.py
│
├── reports/
│   ├── common.py
│   ├── maintenance.py
│   ├── recurrence.py
│   └── templates/
│
├── config/
│   ├── reports.json
│   └── recipients.example.json
│
├── scripts/
│   └── run_report.sh
│
├── tests/
├── data/
├── prepare_release.ps1
├── requirements.txt
├── .env.example
├── .gitignore
├── VERSION
└── README.md
```

## Requirements

- Python 3.
- Access to the Zabbix API.
- Valid Zabbix API token.
- Appropriate read permissions.
- SMTP relay access for email distribution.
- Linux or Windows.

Python dependencies are defined in `requirements.txt`.

## Installation

Download or clone the repository.

```bash
git clone <repository-url>
cd ZabbixEnvironmentAssessment
```

Create a Python virtual environment:

```bash
python3 -m venv .venv
```

Linux:

```bash
source .venv/bin/activate
```

Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Configuration

Create the local configuration files.

Linux:

```bash
cp .env.example .env
cp config/recipients.example.json config/recipients.json
```

Windows:

```powershell
Copy-Item .env.example .env
Copy-Item config/recipients.example.json config/recipients.json
```

### Zabbix Configuration

Configure the following variables in `.env`:

```ini
ENVIRONMENT_ID=ZABBIX

ZABBIX_URL=
ZABBIX_TOKEN=
ZABBIX_TIMEOUT=60
ZABBIX_VERIFY_SSL=true
```

Use a dedicated API token with the minimum permissions
required for the assessment scope.

### SMTP Configuration

```ini
SMTP_HOST=
SMTP_PORT=25
SMTP_USERNAME=
SMTP_TIMEOUT=30
SMTP_STARTTLS=true
SMTP_VERIFY_SSL=true
```

The current EmailService uses an SMTP relay.

`SMTP_USERNAME` defines the sender address and does not
perform SMTP authentication.

The legacy aliases `SMTP_SERVER` and `SMTP_SENDER`
are also supported.

Keep SSL certificate verification enabled whenever possible.

### Report Configuration

Report behavior and governance policies are defined in:

```text
config/reports.json
```

Maintenance configuration example:

```json
{
    "maintenance": {
        "enabled": true,
        "report_days": 7,
        "standard_days": 7,
        "permanent_days": 31,
        "expiring_days": 7,
        "email": {
            "enabled": false,
            "recipients": ["operations"],
            "attachment": true
        }
    }
}
```

Email distribution is disabled by default.

Enable email distribution only after validating the SMTP
configuration, generated reports and recipient groups.

### Email Distribution Groups

Recipient groups are defined in:

```text
config/recipients.json
```

Example:

```json
{
    "operations": {
        "to": [],
        "cc": []
    },
    "management": {
        "to": [],
        "cc": []
    },
    "sre": {
        "to": [],
        "cc": []
    }
}
```

Recipient groups can be reused by multiple reports.

Duplicate addresses are removed automatically.

## Usage

The `main.py` file is the central application entry point.

```bash
python main.py --help
```

Display the application version:

```bash
python main.py --version
```

### Environment Assessment

```bash
python main.py environment
```

For backward compatibility, running the application without
arguments executes the Environment Assessment.

```bash
python main.py
```

The assessment provides:

- Total, enabled and disabled hosts.
- Host groups.
- Operational and administrative proxies.
- Templates.
- Items and unsupported items.
- Triggers.
- Discovery rules.
- Actions.
- Administrative resources.

The result is returned as structured JSON.

### Maintenance Assessment

Generate compact JSON:

```bash
python main.py maintenance
```

Generate detailed JSON:

```bash
python main.py maintenance --detailed
```

Export detailed inventory:

```bash
python main.py maintenance --detailed > maintenance_detailed.json
```

Generate HTML reports without sending email:

```bash
python main.py maintenance --report
```

Collect, generate and distribute the weekly report:

```bash
python main.py maintenance --send
```

The `--send` argument executes the complete reporting workflow:

1. Load application configuration.
2. Collect detailed maintenance information.
3. Validate collection results.
4. Generate HTML reports.
5. Resolve email distribution groups.
6. Send the report through the SMTP relay.

No intermediate JSON export is required.

Email distribution requires explicit execution with `--send`
and email distribution enabled in `config/reports.json`.

#### Maintenance Indicators

- Monitored hosts.
- Hosts currently in blackout.
- Hosts outside blackout.
- Blackout ratio.
- Hosts with and without data collection.
- Associated maintenance configurations.
- Valid, future and expired configurations.
- Maintenance policy classification.
- Configurations requiring review.
- Recently expired and upcoming expiration indicators.

#### Maintenance Policy

| Classification | Default policy |
|---|---|
| Standard | Up to 7 days |
| Exception | Over 7 and up to 30 days |
| Extended | Over 30 days |
| Recurring | Scheduled operational maintenance |
| Unknown | Insufficient classification data |

Policy classification does not confirm operational authorization.

Configuration validity does not necessarily represent continuous
blackout duration.

#### Maintenance Reports

The executive email body contains:

- Monitoring Overview.
- Blackout Age.
- Maintenance Policy.
- Weekly Activity.

The interactive HTML attachment additionally provides:

- Maintenance Inventory.
- Hosts Currently in Blackout.
- Global inventory search.
- Independent table pagination.
- 50 records per page.
- Offline browser access.

Generated reports are stored in:

```text
data/reports/
├── ZABBIX_Maintenance_YYYY-WXX_email.html
└── ZABBIX_Maintenance_YYYY-WXX.html
```

### Trigger Recurrence Assessment

```bash
python main.py recurrence
```

The recurrence module identifies frequently recurring triggers
and supports operational problem management.

#### Simple Report

- Top 50 recurring triggers.
- Ranking position.
- Host.
- Problem description.
- Severity.
- HTML email body.

#### Complete Report

- Weekly event comparison.
- Recurrence trends.
- Priority recurrence overview.
- Detailed CSV export.

The existing recurrence report and email entry points are retained
during the transition to the centralized ReportService.

Centralized recurrence reporting and email distribution are
currently under development.

### Migration Assessment

```bash
python main.py migration
```

Provides infrastructure information to support Zabbix
upgrade and migration planning.

- Proxy inventory.
- Proxy connectivity.
- Proxy mapping.
- Monitored host distribution.
- Administrative proxy identification.
- Migration readiness indicators.

## Command Reference

| Command | Purpose |
|---|---|
| `python main.py` | Default Environment Assessment |
| `python main.py environment` | Environment JSON |
| `python main.py maintenance` | Maintenance JSON |
| `python main.py maintenance --detailed` | Detailed inventory |
| `python main.py maintenance --report` | Generate HTML reports |
| `python main.py maintenance --send` | Generate and send report |
| `python main.py recurrence` | Recurrence assessment |
| `python main.py migration` | Migration assessment |
| `python main.py --version` | Application version |
| `python main.py --help` | Command reference |

## Zabbix and Grafana Integration

Assessment results are returned as structured JSON.

The compact output can be consumed by a Zabbix Master Item
and processed through dependent items.

```mermaid
flowchart LR
    A[Assessment Collector] --> B[Master JSON]
    B --> C[Zabbix Master Item]
    C --> D[Dependent Items]
    D --> E[Grafana]
```

The Environment Assessment preserves the default execution
behavior to support existing integrations.

Maintenance metrics can also be collected independently.

The application does not require Grafana to generate reports.

## Linux Automation

The application supports direct execution through Python
without requiring Flask or an additional REST API.

Example weekly Maintenance Report schedule:

```cron
0 7 * * 1 /opt/ZabbixEnvironmentAssessment/.venv/bin/python /opt/ZabbixEnvironmentAssessment/main.py maintenance --send >> /opt/ZabbixEnvironmentAssessment/logs/maintenance.log 2>&1
```

Before enabling scheduled execution:

- Validate the Python environment.
- Configure local credentials.
- Configure recipient groups.
- Validate SMTP distribution.
- Create the log directory.
- Verify filesystem permissions.
- Configure concurrency protection where required.

Linux deployment and scheduler integration must be validated
before production use.

## Compatibility

| Platform | Status |
|---|---|
| Zabbix 6.0 LTS | Environment and Maintenance validated |
| Zabbix 7.0 LTS | Previous collector versions validated |
| Zabbix 8.0 | Planned validation |
| Windows | Development and testing |
| Linux | Target deployment platform |

API behavior may vary between Zabbix versions.

## Testing

Validate Python syntax:

```bash
python -m compileall modules collectors reports main.py
```

Run Maintenance policy unit tests:

```bash
python -m unittest discover -s tests -p "test_maintenance_policy.py" -v
```

API compatibility tests require a valid local Zabbix configuration.

## Release Preparation

A Windows PowerShell utility is provided to prepare
a sanitized copy of the project for distribution.

```powershell
powershell.exe -NoProfile -File .\prepare_release.ps1
```

The release preparation process:

- Copies allowed source files.
- Excludes local credentials.
- Excludes recipient lists.
- Excludes generated assessment data.
- Disables email distribution in the release copy.
- Sanitizes authorized presentation references.
- Scans source files for potentially sensitive information.
- Generates a local security audit.
- Blocks releases with unresolved findings.

Local sanitization rules are required in:

```text
config/release_rules.json
```

The original development project is not modified.

A successful scan indicates that no configured rules detected
potentially sensitive references.

Manual source review and publication authorization
remain mandatory.

## Security

- Use dedicated read-only API tokens.
- Apply the principle of least privilege.
- Keep SSL verification enabled.
- Never commit credentials.
- Never commit real email distribution lists.
- Never publish customer inventory data.
- Review generated reports before distribution.
- Review source code before publication.

The following files and directories must remain local:

```text
.env
config/recipients.json
config/release_rules.json
data/reports/
data/snapshots/
logs/
maintenance_detailed.json
```

## Development Principles

- Reuse existing components.
- Avoid duplicated business logic.
- Preserve existing operational integrations.
- Separate collection from presentation.
- Maintain structured JSON contracts.
- Centralize configuration.
- Minimize external dependencies.
- Prioritize operational reliability.
- Keep deployment simple.

## Roadmap

### Version 2.0.0-alpha.1

- [x] Initial project structure
- [x] Shared API service
- [x] Centralized configuration
- [x] Recipient service
- [x] Maintenance assessment
- [x] Maintenance policy classification

### Version 2.0.0-alpha.2

- [x] Central application entry point
- [x] Independent Environment Assessment entry point
- [x] Backward-compatible default execution
- [x] Shared ReportService
- [x] Automated Maintenance reporting workflow
- [x] Interactive HTML pagination
- [x] SMTP configuration compatibility
- [x] Release sanitization
- [ ] Final SMTP delivery validation
- [ ] Linux deployment validation

### Next Releases

- [ ] Recurrence ReportService integration
- [ ] Unified recurrence reporting workflow
- [ ] Linux scheduler validation
- [ ] Zabbix 8.0 compatibility
- [ ] Local snapshot history
- [ ] Flask web application
- [ ] REST API
- [ ] Report Center
- [ ] Optional container deployment

## Project Status

Version 2.0.0-alpha.4 is under active development.

The current priority is production validation of automated
Maintenance reporting and consolidation of Trigger Recurrence.

The future web application will remain optional and will not
be required for scheduled collection or report distribution.

## License

License information will be defined before public distribution.

## Author

Developed and maintained by Rui Augusto Penteado.

Monitoring & Observability | SRE | Automation

---

**Zabbix Environment Assessment**

Monitoring Governance · Operational Reliability · Continuous Improvement

## Maintenance reporting (alpha.4)

- `python main.py maintenance --report`: detailed governance report.
- `python main.py maintenance --simple --report`: operational summary and searchable HTML.
- `python main.py maintenance --annual --report`: year-to-date inventory with monthly filtering.
- Replace `--report` with `--send` to distribute using local email configuration.
- Permanent configurations exceed 31 days; the annual permanent tab includes only currently valid configurations. Deleted configurations are not recoverable from the current API inventory.
- Release preparation produces a timestamped review folder and a fixed-name deployment ZIP with SHA256 checksum. Local configuration and generated data must not be published.
