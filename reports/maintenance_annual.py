"""Operational maintenance inventory, with offline search and email summary."""
import argparse
import json
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from reports.maintenance_simple import stamp


def generate(data, output):
    meta = data['metadata']
    if meta['collection_status'] != 'success' or meta['metrics_missing'] != 0:
        raise ValueError('Incomplete collection')
    now = int(datetime.strptime(meta['collected_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp())
    year = datetime.fromtimestamp(now, timezone.utc).year
    period_start = int(datetime(year, 1, 1, tzinfo=timezone.utc).timestamp())
    period_end = int(datetime(year + 1, 1, 1, tzinfo=timezone.utc).timestamp())
    seen = set()
    buckets = {'active': [], 'upcoming': [], 'expired': [], 'permanent': []}
    observed = {str(h['maintenanceid']) for h in data['details']['hosts_in_blackout']}
    for r in data['details']['maintenance_configurations']:
        start, end = int(r['active_since']), int(r['active_till'])
        mid = str(r['maintenanceid'])
        if mid in seen or end <= start or end <= period_start or start >= period_end:
            continue
        seen.add(mid)
        if end - start > 31 * 86400:
            if not start <= now < end:
                continue
            key = 'permanent'
        elif end <= now:
            key = 'expired'
        elif start > now:
            key = 'upcoming'
        else:
            key = 'active'
        months = []
        for month in range(1, 13):
            left = int(datetime(year, month, 1, tzinfo=timezone.utc).timestamp())
            right = int(datetime(year + (month == 12), month % 12 + 1, 1, tzinfo=timezone.utc).timestamp())
            if start < right and end > left:
                months.append(str(month))
        hosts = sorted({str(h.get('host') or h.get('name') or h['hostid']) for h in r.get('hosts', [])})
        groups = sorted({str(g['name']) for g in (r.get('hostgroups') or r.get('groups') or [])})
        periods = []
        for p in r.get('timeperiods', []):
            kind = {0:'One time',2:'Daily',3:'Weekly',4:'Monthly'}.get(int(p['timeperiod_type']), 'Unknown')
            periods.append('{} | {} min'.format(kind, int(p['period']) // 60))
        status = {'active':'Valid now', 'upcoming':'Upcoming', 'expired':'Expired', 'permanent':'Valid now'}[key]
        if key in ('active', 'permanent') and str(r['maintenanceid']) in observed:
            status = 'Blackout observed'
        inv = '<details><summary>{} direct hosts / {} groups</summary><div class="host-list">{}</div><div>Groups: {}</div></details>'.format(len(hosts),len(groups),escape(', '.join(hosts)),escape(', '.join(groups)))
        buckets[key].append('<tr data-tab="{}" data-months="{}"><td><span class="maint-title">{}</span><span class="maint-desc">{}</span></td><td><span class="badge {}-bg">{}</span><p>{}<br>{}</p></td><td>{}</td><td>{}</td></tr>'.format(key,' '.join(months),escape(str(r.get('name',''))),escape(str(r.get('description',''))), 'active' if key in ('active','permanent') else 'expired' if key=='expired' else 'approaching',status,stamp(start),stamp(end),'<br>'.join(escape(p) for p in periods),inv))
    env = escape(str(meta['environment_id']))
    counts = {k:len(v) for k,v in buckets.items()}
    tabs = ''.join('<button class="tab-link" data-key="{}">{} ({})</button>'.format(k,label,counts[k]) for k,label in [('all','All'),('active','Active Now'),('upcoming','Upcoming'),('expired','Expired'),('permanent','Permanent')] if k!='all')
    tabs = '<button class="tab-link active" data-key="all">All ({})</button>'.format(sum(counts[k] for k in ('active','upcoming','expired')))+tabs
    template = Path(__file__).parent / 'templates' / 'maintenance_annual.html'
    html = template.read_text(encoding='utf-8').replace('@@TABS@@',tabs).replace('@@ROWS@@',''.join(row for rows in buckets.values() for row in rows)).replace('@@META@@',env+' | '+stamp(period_start)+' - '+stamp(now))
    body = (Path(__file__).parent / 'templates' / 'maintenance_annual_email.html').read_text(encoding='utf-8')
    for token, value in [('@@ENV@@', env), ('@@PERMANENT@@', counts['permanent']), ('@@ACTIVE@@', counts['active']), ('@@EXPIRED@@', counts['expired']), ('@@UPCOMING@@', counts['upcoming']), ('@@PERIOD_START@@', stamp(period_start)), ('@@PERIOD_END@@', stamp(now)), ('@@STAMP@@', stamp(now))]:
        body = body.replace(token, str(value))
    output = Path(output); output.mkdir(parents=True,exist_ok=True)
    year = datetime.fromtimestamp(now,timezone.utc).year
    base = '{}_Maintenance_{:04d}_annual'.format(re.sub(r'[^A-Za-z0-9_-]','_',str(meta['environment_id'])),year)
    email, attachment = output/(base+'_email.html'), output/(base+'.html')
    email.write_text(body,encoding='utf-8'); attachment.write_text(html,encoding='utf-8')
    return email, attachment


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('json'); parser.add_argument('--output',default='data/reports'); args=parser.parse_args()
    with open(args.json,encoding='utf-8-sig') as f:
        print(generate(json.load(f),args.output))
