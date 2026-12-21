# Zabbix Environment Assessment

![Version](https://img.shields.io/badge/version-2.0.0-blue)
![Python](https://img.shields.io/badge/Python-3.x-blue)
![Zabbix](https://img.shields.io/badge/Zabbix-6.0%20%7C%207.0-red)
![Status](https://img.shields.io/badge/status-active%20development-orange)

Independent assessment and monitoring governance toolkit for Zabbix environments.

Designed to provide operational visibility, configuration inventory, maintenance governance, trigger recurrence analysis, and migration readiness through automated data collection and reporting.

**CLI First · Web Optional · API Ready**

---

## Overview

Zabbix Environment Assessment extends the operational visibility of Zabbix by collecting, processing, and consolidating information through its native API.

The project focuses on monitoring governance, operational reliability, continuous improvement, and problem management.

Each deployment operates independently and is dedicated to a single Zabbix instance.

No direct database access or modifications to the monitored environment are required.

## Key Features

- Read-only Zabbix API integration.
- Environment inventory and configuration assessment.
- Maintenance and blackout governance.
- Recurring trigger analysis.
- Migration readiness assessment.
- Structured JSON output.
- Executive HTML reports.
- Interactive offline HTML reports.
- CSV exports.
- SMTP email distribution.
- Centralized report configuration.
- Reusable email distribution groups.
- Linux scheduler integration.

## Architecture

```mermaid
flowchart TD
    ZBX[Zabbix API] --> API[Zabbix Service]

    API --> ENV[Environment Collector]
    API --> MNT[Maintenance Collector]
    API --> REC[Recurrence Collector]
    API --> MIG[Migration Collector]

    ENV --> JSON[Structured JSON]
    MNT --> JSON
    REC --> JSON
    MIG --> JSON

    JSON --> REP[Report Generators]

    REP --> HTML[HTML Reports]
    REP --> CSV[CSV Reports]
    REP --> SMTP[Email Service]

    JSON --> MASTER[Zabbix Master Item]
    MASTER --> DEP[Dependent Items]
    DEP --> GRAFANA[Grafana Dashboards]
```

The collection and reporting components are designed to operate independently of a web application.

## Assessment Modules

### Environment Assessment

Provides a consolidated inventory of the monitoring platform.

- Hosts and monitored hosts.
- Host groups.
- Proxies.
- Templates.
- Items and unsupported items.
- Triggers.
- Discovery rules.
- Actions.
- Administrative resources.

The resulting JSON can be used for administrative dashboards and monitoring platform governance.

### Maintenance Assessment

Provides operational visibility into maintenance configurations and monitoring blackout status.

#### Monitoring Overview

- Total monitored hosts.
- Hosts currently in maintenance.
- Hosts outside maintenance.
- Blackout ratio.
- Hosts with data collection.
- Hosts without data collection.
- Associated maintenance configurations.

#### Maintenance Governance

Maintenance configurations are classified according to configurable operational policies.

| Classification | Default policy |
|---|---|
| Standard | Up to 7 days |
| Exception | Over 7 and up to 30 days |
| Extended | Over 30 days |
| Recurring | Scheduled operational maintenance |
| Unknown | Insufficient classification data |

Exceptions and recurring schedules may require operational authorization.

Configuration validity does not necessarily represent continuous blackout duration.

#### Weekly Maintenance Report

The report provides:

- Executive monitoring overview.
- Blackout age distribution.
- Maintenance policy classification.
- Configurations expired during the last 7 days.
- Configurations expiring during the next 7 days.
- Upcoming maintenance configurations.
- Interactive maintenance inventory.
- Detailed blackout host inventory.
- Dynamic search.
- Independent pagination with 50 records per page.

The interactive HTML report operates offline without external dependencies.

### Trigger Recurrence Assessment

Identifies recurring problems based on historical Zabbix events.

Designed to support problem management and reduce repetitive operational incidents.

#### Simple Report

- Top 50 recurring triggers.
- All severity levels.
- Ranking position.
- Host.
- Problem description.
- Severity.
- HTML email body without attachments.

#### Complete Report

- Weekly event comparison.
- Recurrence trends.
- Trigger behavior analysis.
- Priority recurrence overview.
- Detailed CSV export.

### Migration Assessment

Provides infrastructure information to support Zabbix upgrade and migration planning.

- Proxy inventory.
- Proxy connectivity.
- Proxy mapping.
- Monitored host distribution.
- Administrative proxy identification.
- Migration readiness indicators.

## Project Structure

```text
ZabbixEnvironmentAssessment/
├── collectors/
│   ├── environment.py
│   ├── maintenance/
│   ├── recurrence/
│   └── migration/
├── config/
│   ├── reports.json
│   └── recipients.example.json
├── modules/
│   ├── config_service.py
│   ├── zabbix_service.py
│   ├── email_service.py
│   ├── recipient_service.py
│   └── exceptions.py
├── reports/
│   ├── common.py
│   ├── maintenance.py
│   ├── recurrence.py
│   └── templates/
├── scripts/
│   └── run_report.sh
├── tests/
├── data/
├── main.py
├── maintenance.py
├── recurrence.py
├── migration.py
├── recurrence_report.py
├── recurrence_email.py
├── requirements.txt
├── .env.example
├── .gitignore
├── VERSION
└── README.md
```

## Requirements

- Python 3.
- Access to the Zabbix API.
- A valid Zabbix API token.
- Appropriate read permissions.
- SMTP server access for email distribution.
- Linux or Windows.

Python dependencies are defined in `requirements.txt`.

## Installation

Clone the repository:

```bash
git clone <repository-url>

cd ZabbixEnvironmentAssessment
```

Create a virtual environment:

```bash
python3 -m venv .venv
```

Activate the virtual environment on Linux:

```bash
source .venv/bin/activate
```

On Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Configuration

Create the local configuration files from the provided examples.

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

### Zabbix Connection

Configure the Zabbix API connection in `.env`.

```ini
ENVIRONMENT_ID=ZABBIX

ZABBIX_URL=
ZABBIX_TOKEN=
ZABBIX_TIMEOUT=60
ZABBIX_VERIFY_SSL=true
```

Use a dedicated API token with the minimum permissions required for the assessment scope.

### Report Configuration

Report policies are managed through:

```text
config/reports.json
```

Example maintenance configuration:

```json
{
    "maintenance": {
        "enabled": true,
        "report_days": 7,
        "standard_days": 7,
        "exception_days": 30,
        "long_term_days": 30,
        "expiring_days": 7,
        "email": {
            "enabled": false,
            "recipients": ["operations"],
            "attachment": true
        }
    }
}
```

Email distribution must remain disabled until configuration and report validation are completed.

### Email Distribution Groups

Reusable recipient groups are defined in:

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
    }
}
```

The recipient service is designed to consolidate distribution groups and remove duplicate addresses.

SMTP credentials must be configured locally using the variables defined in `.env.example`.

## Usage

### Environment Assessment

```bash
python main.py
```

### Maintenance Assessment

Generate the compact JSON output:

```bash
python maintenance.py
```

Generate the detailed inventory:

```bash
python maintenance.py --detailed > maintenance_detailed.json
```

Generate the executive email body and interactive HTML report:

```bash
python -c "import json; from reports.maintenance import generate; print(generate(json.load(open('maintenance_detailed.json', encoding='utf-8-sig')), 'data/reports'))"
```

Generated files:

```text
data/reports/
├── ZABBIX_Maintenance_YYYY-WXX_email.html
└── ZABBIX_Maintenance_YYYY-WXX.html
```

### Trigger Recurrence Assessment

```bash
python recurrence.py > recurrence.json
```

Generate the simplified report:

```bash
python recurrence_report.py recurrence.json --simple
```

Generate the complete report:

```bash
python recurrence_report.py recurrence.json --complete
```

Preview email distribution:

```bash
python recurrence_email.py recurrence.json --simple
```

Send the report:

```bash
python recurrence_email.py recurrence.json --simple --send
```

The recurrence email entry points are retained from the previous implementation. Review their configuration requirements before enabling email distribution.

### Migration Assessment

```bash
python migration.py
```

## Zabbix and Grafana Integration

Assessment results are returned as structured JSON.

The compact JSON output can be collected through a Zabbix Master Item and processed using dependent items.

```mermaid
flowchart LR
    A[Assessment Collector] --> B[Master JSON]
    B --> C[Zabbix Master Item]
    C --> D[Dependent Items]
    D --> E[Grafana]
```

This approach allows assessment metrics to be stored, visualized, and monitored using the existing observability infrastructure.

The application does not require Grafana to generate reports.

## Automation

The project is designed to support scheduled execution using:

- Linux crontab.
- systemd timers.
- Shell scripts.
- Windows Task Scheduler.

The collectors can run directly through Python without requiring a web application or an additional REST API.

The unified report execution pipeline is currently under development.

## Compatibility

| Platform | Status |
|---|---|
| Zabbix 6.0 LTS | Maintenance collection validated |
| Zabbix 7.0 LTS | Previous collector versions validated |
| Zabbix 8.0 | Planned validation |
| Linux | Target deployment platform |
| Windows | Development and testing |

API behavior may vary between Zabbix versions.

Compatibility tests are provided to support validation before deployment.

## Testing

Validate Python syntax:

```bash
python -m compileall modules collectors reports
```

Run unit tests:

```bash
python -m unittest discover -s tests -p "test_maintenance_policy.py" -v
```

API compatibility tests require a valid local Zabbix configuration and should be executed separately.

## Security

- Use dedicated API tokens.
- Apply the principle of least privilege.
- Keep SSL certificate verification enabled.
- Never commit API tokens or SMTP credentials.
- Never publish customer-specific inventory data.
- Keep generated reports outside version control.
- Validate recipient groups before enabling email distribution.
- Review generated reports before external distribution.

The following files and directories must remain local:

```text
.env
config/recipients.json
data/reports/
data/snapshots/
logs/
maintenance_detailed.json
```

## Development Principles

- Reuse existing components.
- Avoid duplicated business logic.
- Keep collectors independent from presentation layers.
- Maintain structured JSON contracts.
- Separate configuration from implementation.
- Minimize external dependencies.
- Prioritize operational reliability.
- Keep deployment simple.
- Avoid unnecessary infrastructure requirements.

## Roadmap

### Version 2.0 — Core Consolidation

- [x] Shared Zabbix API service
- [x] Centralized configuration
- [x] Recipient service
- [x] Maintenance assessment
- [x] Maintenance policy classification
- [x] Maintenance HTML reports
- [x] Interactive inventory pagination
- [x] Zabbix 6.0 maintenance collection validation
- [ ] Maintenance SMTP integration
- [ ] Recurrence v2 integration
- [ ] Unified report service
- [ ] Unified CLI
- [ ] Linux scheduler validation
- [ ] Production release

### Future Evolution

- [ ] Local snapshot history
- [ ] Flask web application
- [ ] REST API
- [ ] Report Center
- [ ] Zabbix 8.0 compatibility
- [ ] Optional container deployment

## Project Status

Version 2.0 is currently under active development.

The current priority is the consolidation and production validation of Maintenance and Trigger Recurrence reporting.

The web application is planned as an optional extension and will not be required for scheduled collection or email distribution.

## License

License information will be defined before public distribution.

## Author

Developed and maintained by Rui Augusto Penteado.

Monitoring & Observability | SRE | Automation

---

**Zabbix Environment Assessment**

Monitoring Governance · Operational Reliability · Continuous Improvement
