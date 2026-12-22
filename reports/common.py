from html import escape

def esc(value):
    return escape(str(value if value is not None else "—"))

def number(value):
    return format(value, ",").replace(",", ".")

def pct(value):
    return "—" if value is None else ("{:+.2f}%".format(value)).replace(".", ",")

def table(headers, rows):
    style = "padding:8px;border-bottom:1px solid #dce5ef;text-align:left;vertical-align:top"
    head = "".join('<th style="{};background:#e5eff9">{}</th>'.format(style, esc(h)) for h in headers)
    body = "".join("<tr>" + "".join('<td style="{}">{}</td>'.format(style, esc(v)) for v in row) + "</tr>" for row in rows)
    return '<table width="100%" cellspacing="0" style="font-size:13px;border-collapse:collapse"><thead><tr>'+head+"</tr></thead><tbody>"+body+"</tbody></table>"

def safe_csv(value):
    if isinstance(value,str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value

def delta(a,b):
    return (a-b)*100/b if b else None

def color(v):
    return "#3978b9" if v is None or v == 0 else ("#b42318" if v > 0 else "#18734b")

def card(label,value,detail,c):
    return '<td width="33%" style="padding:5px"><table role="presentation" width="100%" cellspacing="0" style="background:#f1f6fc;border-top:4px solid {3}"><tr><td style="padding:15px"><span style="font-size:11px;color:#48617e;font-weight:bold">{0}</span><br><span style="font-size:30px;font-weight:bold;color:#163b65">{1}</span><br><span style="font-size:12px;color:{3}">{2}</span></td></tr></table></td>'.format(esc(label),esc(value),esc(detail),c)

def bar(value,maximum,c):
    w=100*value/maximum if maximum else 0
    if not w: return '<table role="presentation" width="100%" cellspacing="0"><tr><td bgcolor="#edf2f7" height="18">&nbsp;</td></tr></table>'
    rest='<td width="{:.2f}%" bgcolor="#edf2f7">&nbsp;</td>'.format(100-w) if w<100 else ''
    return '<table role="presentation" width="100%" cellspacing="0"><tr><td width="{:.2f}%" bgcolor="{}" height="18">&nbsp;</td>{}</tr></table>'.format(w,c,rest)


def cards(items):
    return '<table role="presentation" width="100%" cellspacing="0"><tr>' + "".join(card(k, v, "", c) for k, v, c in items) + "</tr></table>"


def parse_timestamp(value):
    from datetime import datetime, timezone
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
