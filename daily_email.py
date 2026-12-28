"""Scheduled report. No mail is sent on import or a dashboard refresh."""
import os, smtplib, ssl
from email.message import EmailMessage
from html import escape
from monitor import today, load, build, table, history, summary, report, pd

ADDRESS='anuj@anujvarma.com'

def render(df,hist):
    date=str(hist.index[-1].date())
    stats=summary(hist)
    label=hist.Band.iloc[-1]
    score='Incomplete data' if pd.isna(stats['LSI']) else f"{stats['LSI']:.1f}/100 · {label}"
    subject=f"Liquidity Is King | {score} | {date}"
    def fmt(k):
        v=stats[k]
        return '—' if pd.isna(v) else (f'{v:+.1f}' if 'change' in k else f'{v:.1f}')
    line=f"7d {fmt('7d change')} pts  ·  30d {fmt('30d change')} pts  ·  90d peak {fmt('90d peak')} ({hist.LSI.tail(90).count()}/90 days)"
    note=f"Coverage {hist['Coverage %'].iloc[-1]:.0f}% · All ten indicators required. Dates below are observation dates. Weekly series may lag. Scores use heuristic thresholds."
    colors={'High':'#ffdcd5','Watch':'#ffebbb','Normal':'#d6f0e5'}
    rows=[]
    for _,r in df.iterrows():
        pts='—' if pd.isna(r.Points) else f'{r.Points:.1f}'
        rows.append(f"""<tr><td>{escape(r.Indicator)}<br><small>{r['As of']}</small></td>
        <td>{escape(r.Latest)}</td><td bgcolor="{colors.get(r.Risk,'#e5e7eb')}">{r.Risk}</td><td>{pts}</td></tr>""")
    html=f"""<html><body style="font:15px Arial;color:#133e3b"><div style="max-width:650px;background:#fffcf5">
    <div style="background:#064d48;color:white;padding:18px">LIQUIDITY IS KING &nbsp; / &nbsp; {date}
    <h2 style="margin:12px 0">{score}</h2>{line}</div>
    <p>{note}</p><table width="100%" cellpadding="7" cellspacing="1" style="font-size:14px;text-align:left">
    <tr bgcolor="#dbede9"><th>Indicator</th><th>Latest</th><th>Risk</th><th>Points</th></tr>
    {''.join(rows)}</table><p>Higher scores indicate more stress. The CSV includes weekly changes, weights and thresholds.</p>
    </div></body></html>"""
    text=subject+'\n'+line+'\n'+note+'\n'+df.to_string(index=False)
    return subject,text,html

def send(df,hist,csv):
    password=os.environ.get('EMAIL_PASSWORD','').replace(' ','')
    if not password:
        raise SystemExit('Set EMAIL_PASSWORD in repository Actions secrets.')
    subject,text,html=render(df,hist)
    msg=EmailMessage()
    msg['Subject']=subject
    msg['From']=msg['To']=ADDRESS
    msg.set_content(text)
    msg.add_alternative(html,subtype='html')
    msg.add_attachment(csv.encode('utf-8-sig'),maintype='text',subtype='csv',filename='daily.csv')
    with smtplib.SMTP_SSL('smtp.gmail.com',465,timeout=30,context=ssl.create_default_context()) as smtp:
        smtp.login(ADDRESS,password)
        smtp.send_message(msg,from_addr=ADDRESS,to_addrs=[ADDRESS])

if __name__=='__main__':
    now=today()
    data=build(load())
    df=table(data,now)
    hist=history(data,now)
    csv=report(df,hist).to_csv(index=False)
    hist.to_csv('history.csv')
    with open('daily.csv','w',encoding='utf-8') as f:
        f.write(csv)
    try:
        send(df,hist,csv)
    except (OSError,smtplib.SMTPException) as exc:
        raise SystemExit('Mail delivery failed. Check SMTP access and app password. '+type(exc).__name__) from None
    print('SMTP accepted the report.')
    if pd.isna(hist.LSI.iloc[-1]):
        print('::warning::Incomplete inputs. Sent available readings without a score.')
