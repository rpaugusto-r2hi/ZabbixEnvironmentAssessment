"""Operational maintenance inventory, with offline search and email summary."""
import argparse
import json
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from collectors.maintenance.policy import classify


def stamp(value):
    return datetime.fromtimestamp(int(value), timezone.utc).strftime('%d/%m/%Y %H:%M UTC')


def generate(data, output):
    meta = data['metadata']
    if meta['collection_status'] != 'success' or meta['metrics_missing'] != 0:
        raise ValueError('Incomplete collection')
    now = int(datetime.strptime(meta['collected_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp())
    period_start = now - 31 * 86400
    buckets = {'active': [], 'upcoming': [], 'expired': []}
    observed = {str(h['maintenanceid']) for h in data['details']['hosts_in_blackout']}
    for r in data['details']['maintenance_configurations']:
        if classify(r)['policy'] == 'permanent':
            continue
        start, end = int(r['active_since']), int(r['active_till'])
        if end <= now:
            if end < period_start:
                continue
            key = 'expired'
        elif start > now:
            key = 'upcoming'
        else:
            key = 'active'
        hosts = sorted({str(h.get('host') or h.get('name') or h['hostid']) for h in r.get('hosts', [])})
        groups = sorted({str(g['name']) for g in (r.get('hostgroups') or r.get('groups') or [])})
        periods = []
        for p in r.get('timeperiods', []):
            kind = {0:'One time',2:'Daily',3:'Weekly',4:'Monthly'}.get(int(p['timeperiod_type']), 'Unknown')
            periods.append('{} | {} min'.format(kind, int(p['period']) // 60))
        status = {'active':'Valid now', 'upcoming':'Upcoming', 'expired':'Expired'}[key]
        if key == 'active' and str(r['maintenanceid']) in observed:
            status = 'Blackout observed'
        inv = '<details><summary>{} direct hosts / {} groups</summary><div class="host-list">{}</div><div>Groups: {}</div></details>'.format(len(hosts),len(groups),escape(', '.join(hosts)),escape(', '.join(groups)))
        buckets[key].append('<tr data-tab="{}"><td><span class="maint-title">{}</span><span class="maint-desc">{}</span></td><td><span class="badge {}-bg">{}</span><p>{}<br>{}</p></td><td>{}</td><td>{}</td></tr>'.format(key,escape(str(r.get('name',''))),escape(str(r.get('description',''))), 'active' if key=='active' else 'expired' if key=='expired' else 'approaching',status,stamp(start),stamp(end),'<br>'.join(escape(p) for p in periods),inv))
    env = escape(str(meta['environment_id']))
    counts = {k:len(v) for k,v in buckets.items()}
    tabs = ''.join('<button class="tab-link" data-key="{}">{} ({})</button>'.format(k,label,counts[k]) for k,label in [('all','All'),('active','Active Now'),('upcoming','Upcoming'),('expired','Expired')] if k!='all')
    tabs = '<button class="tab-link active" data-key="all">All ({})</button>'.format(sum(counts.values()))+tabs
    template = Path(__file__).parent / 'templates' / 'maintenance_simple.html'
    html = template.read_text(encoding='utf-8').replace('@@TABS@@',tabs).replace('@@ROWS@@',''.join(row for rows in buckets.values() for row in rows)).replace('@@META@@',env+' | '+stamp(now))
    body = (Path(__file__).parent / 'templates' / 'maintenance_simple_email.html').read_text(encoding='utf-8')
    for token, value in [('@@ENV@@', env), ('@@ACTIVE@@', counts['active']), ('@@EXPIRED@@', counts['expired']), ('@@UPCOMING@@', counts['upcoming']), ('@@PERIOD_START@@', stamp(period_start)), ('@@PERIOD_END@@', stamp(now)), ('@@STAMP@@', stamp(now))]:
        body = body.replace(token, str(value))
    output = Path(output); output.mkdir(parents=True,exist_ok=True)
    year,week,_ = datetime.fromtimestamp(now,timezone.utc).isocalendar()
    base = '{}_Maintenance_{:04d}-W{:02d}_simple'.format(re.sub(r'[^A-Za-z0-9_-]','_',str(meta['environment_id'])),year,week)
    email, attachment = output/(base+'_email.html'), output/(base+'.html')
    email.write_text(body,encoding='utf-8'); attachment.write_text(html,encoding='utf-8')
    return email, attachment


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('json'); parser.add_argument('--output',default='data/reports'); args=parser.parse_args()
    with open(args.json,encoding='utf-8-sig') as f:
        print(generate(json.load(f),args.output))
