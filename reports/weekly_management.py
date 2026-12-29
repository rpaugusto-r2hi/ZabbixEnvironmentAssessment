import csv
import re
from datetime import datetime
from html import escape
from pathlib import Path


def display(value):
    return 'N/A' if value is None else str(value)


def table(headers, rows):
    def cell(value, header=False):
        tag = 'th' if header else 'td'
        bg = '#e5eff9' if header else '#ffffff'
        return '<{0} bgcolor="{1}" style="padding:9px;border-bottom:1px solid #dce5ef;text-align:left;">{2}</{0}>'.format(tag, bg, escape(display(value)))
    return '<table width="100%" cellspacing="0" cellpadding="0" style="font-size:13px;"><tr>' + ''.join(cell(x, True) for x in headers) + '</tr>' + ''.join('<tr>' + ''.join(cell(x) for x in row) + '</tr>' for row in rows) + '</table>'


def generate(data, output_dir, kind):
    if data['period']['type'] != 'previous_week' or data['period']['days'] != 7:
        raise ValueError('Closed weekly period required')
    if data['metadata']['collection_status'] != 'success':
        raise ValueError('Collection failed')
    meta = data['metadata']
    start = datetime.strptime(data['period']['start'][:10], '%Y-%m-%d')
    year, week, _ = start.isocalendar()
    sections = []
    export = []
    def add(title, headers, rows):
        sections.append('<h2 style="font-size:18px;color:#153d69;">' + escape(title) + '</h2>' + table(headers, rows))
        for row in rows:
            for key, value in zip(headers[1:], row[1:]):
                export.append((title, row[0], key, value))
    if kind == 'operational':
        title = 'Weekly Operational & ITSM Assessment'
        op, itsm = data['operational_insights'], data['itsm_correlation']
        if any(b['status'] != 'success' for b in (op, itsm)):
            raise ValueError('Analysis failed')
        add('Weekly comparison', ['Metric', 'Current', 'Previous', 'Variation (%)'], [
            ('Monitoring events', op['total_events'], op['previous_period_events'], op['period_variation_pct']),
            ('Unique INC references', itsm['unique_incidents'], itsm['previous_period_incidents'], itsm['incident_variation_pct'])])
        add('Executive summary', ['Metric', 'Value'], [(label, block[key]) for label, block, key in [
            ('Affected assets', op, 'affected_hosts'), ('Recurring triggers (2+)', op, 'recurring_triggers'), ('Recurrence rate (%)', op, 'recurrence_rate_pct'), ('Recovered events', op, 'recovered_events'), ('Active events', op, 'active_events'), ('Unknown recovery', op, 'unknown_recovery_events'), ('Correlated events', itsm, 'correlated_events'), ('Events without INC reference', itsm, 'non_correlated_events'), ('ITSM correlation (%)', itsm, 'correlation_rate_pct'), ('Event/INC links', itsm, 'event_incident_links')]])
        for dim in ('owner', 'company', 'severity'):
            other = {r['value']: r for r in itsm['by_' + dim]}
            add('By ' + dim, ['Value', 'Events', 'Assets', 'Recurrence (%)', 'Unique INCs', 'Correlation (%)'], [(r['value'], r['events'], r['affected_hosts'], r['recurrence_rate_pct'], other[r['value']]['unique_incidents'], other[r['value']]['correlation_rate_pct']) for r in op['by_' + dim]])
        other = {r['value']: r for r in itsm['by_alert_classification']}
        add('Alert classification exposure', ['Classification', 'Events', 'Assets', 'Unique INCs', 'Correlation (%)'], [
            (' / '.join([', '.join(r['component']) or 'Unclassified', ', '.join(r['subcomponent']) or '-', r['classification_status']]), r['events'], r['affected_hosts'], other[r['value']]['unique_incidents'], other[r['value']]['correlation_rate_pct']) for r in op['by_alert_classification']])
        other = {r['date']: r for r in itsm['daily_trend']}
        add('Daily trend (event date)', ['Date', 'Events', 'Unique INCs'], [(r['date'], r['events'], other[r['date']]['unique_incidents']) for r in op['daily_trend']])
        note = 'INC references are not ITSM ticket creation counts. Missing references do not imply integration failure. Multi-valued dimensions and distinct INC counts are not additive.'
    elif kind == 'governance':
        title = 'Weekly Monitoring Governance'
        g = data['monitoring_governance']
        if g['status'] != 'success':
            raise ValueError('Governance failed')
        add('Executive summary', ['Metric', 'Value'], [('Assessed events', g['total_events']), ('Multiple component events', g['multiple_component_events'])])
        add('Alert classification detail', ['Metric', 'Value'], [(k, g[k]) for k in ('classified_events', 'classified_basic_events', 'classified_detailed_events', 'unclassified_events', 'ambiguous_classification_events', 'classification_detail_pct')])
        rows = []
        for dim in ('owner', 'company', 'classification', 'governance'):
            field = dim + '_coverage_pct'
            rows.append((dim, g[field], g['previous_coverage'][field], g['coverage_variation_pp'][dim], (g['unclassified_events'] if dim == 'classification' else g['total_events'] - g['governance_tagged_events'] if dim == 'governance' else g.get('missing_' + dim))))
        add('Tag coverage', ['Dimension', 'Current (%)', 'Previous (%)', 'Change (pp)', 'Missing events'], rows)
        add('Daily coverage', ['Date', 'Owner (%)', 'Company (%)', 'Alert classification (%)', 'Governance (%)'], [(r['date'], r['owner_coverage_pct'], r['company_coverage_pct'], r['classification_coverage_pct'], r['governance_coverage_pct']) for r in g['daily_trend']])
        note = 'Coverage measures non-empty tags, not configuration validity. Component is required; subcomponent is optional. Governance coverage requires owner, company and component. Ambiguous associations are not inferred. Macro audit is excluded.'
    else:
        raise ValueError('Unknown report')
    name = re.sub(r'[^A-Za-z0-9_.-]', '_', meta['environment_id']) + '_' + kind + '_{:04d}-W{:02d}'.format(year, week)
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    body, attachment = out / (name + '.html'), out / (name + '.csv')
    period = data['period']['start'] + ' to ' + data['period']['end_exclusive'] + ' (exclusive)'
    body.write_text('<!DOCTYPE html><html lang="en"><meta charset="utf-8"><body style="font-family:Segoe UI,Arial;color:#163b65;background:#f1f5f9;"><table width="100%" cellspacing="0" cellpadding="0" bgcolor="#ffffff"><tr><td bgcolor="#153d69" style="padding:24px;color:white;"><div>SRE MONITORING &amp; OBSERVABILITY</div><h1 style="font-size:26px;">'+escape(title)+'</h1></td></tr><tr><td style="padding:20px;"><p>'+escape(meta['environment_id']+' | '+period)+'</p>'+''.join(sections)+'<p style="font-size:12px;">'+escape(note)+'</p></td></tr></table></body></html>', encoding='utf-8')
    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
            return "'" + value
        return value
    with attachment.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, delimiter=';'); writer.writerow(['section', 'dimension', 'metric', 'value']); writer.writerows([[safe(v) for v in row] for row in export])
    return body, attachment
