"""Optional scheduled reminders. Default is always dry-run; never sends in tests."""
import os, argparse, smtplib, ssl, uuid
from datetime import datetime, timezone
from email.message import EmailMessage
from zoneinfo import ZoneInfo
from .db import init,connection,rows,row

def quiet(now,start,end):
    hhmm=now.strftime('%H:%M')
    return start<=hhmm<end if start<end else (hhmm>=start or hhmm<end)

def due_for_user(now_local,frequency):
    if frequency=='daily':return True
    if frequency=='weekly':return now_local.weekday()==0
    return frequency=='important'

def collect_due(dry_run=True):
    init();results=[]
    with connection() as c:
        users=rows(c,'''SELECT u.id,u.name,u.email,u.timezone,s.frequency,s.send_time,s.quiet_start,s.quiet_end,s.email_opt_in
          FROM users u JOIN settings s ON s.owner_id=u.id WHERE s.email_opt_in=1 AND u.is_demo=0''')
        for u in users:
            if u['email'].endswith('.invalid') or u['email'].endswith('.local'):continue
            try:local=datetime.now(ZoneInfo(u['timezone']))
            except Exception:continue
            if quiet(local,u['quiet_start'],u['quiet_end']):continue
            if local.strftime('%H:%M')<u['send_time'] or not due_for_user(local,u['frequency']):continue
            today=local.strftime('%Y-%m-%d')
            kind=u['frequency']
            if row(c,'SELECT id FROM deliveries WHERE owner_id=? AND kind=? AND send_date=?',(u['id'],kind,today)):continue
            tasks=rows(c,"""SELECT title,due_date FROM tasks WHERE owner_id=? AND status!='completed' ORDER BY due_date LIMIT 6""",(u['id'],))
            if kind=='important':tasks=[x for x in tasks if x['due_date'] and x['due_date']<=today]
            if not tasks:continue
            subject='StudyFlow AI - '+('Your weekly learning plan' if kind=='weekly' else 'Important deadlines' if kind=='important' else 'Your daily study plan')
            body='Hello '+u['name']+',\n\nHere are your current study priorities:\n\n'+'\n'.join('- '+x['title']+' (due '+str(x['due_date'] or 'unscheduled')+')' for x in tasks)+'\n\nOpen your local StudyFlow app to review them. You can disable email reminders in Account & Settings.'
            results.append({'user_id':u['id'],'email':u['email'],'subject':subject,'body':body,'kind':kind,'date':today})
    return results

def send_mail(record):
    if os.environ.get('STUDYFLOW_ENABLE_EMAIL_SEND')!='1':raise RuntimeError('Sending is disabled. Set STUDYFLOW_ENABLE_EMAIL_SEND=1 explicitly.')
    host=os.environ.get('STUDYFLOW_SMTP_HOST');user=os.environ.get('STUDYFLOW_SMTP_USER');password=os.environ.get('STUDYFLOW_SMTP_PASSWORD')
    port=int(os.environ.get('STUDYFLOW_SMTP_PORT','587'))
    if not all([host,user,password]):raise RuntimeError('SMTP variables missing. This app never asks for a paid API key.')
    msg=EmailMessage();msg['From']=user;msg['To']=record['email'];msg['Subject']=record['subject'];msg.set_content(record['body'])
    with smtplib.SMTP(host,port,timeout=20) as s:s.starttls(context=ssl.create_default_context());s.login(user,password);s.send_message(msg)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--send',action='store_true',help='Actually send to explicitly opted-in student addresses (also requires env flag)')
    args=parser.parse_args();records=collect_due()
    print('Eligible opted-in reminders:',len(records))
    for r in records:
        if not args.send:print('DRY RUN -',r['kind'],r['date'],r['subject']);continue
        try:
            send_mail(r)
            with connection() as c:c.execute('INSERT OR IGNORE INTO deliveries VALUES(?,?,?,?,?,?)',(uuid.uuid4().hex,r['user_id'],r['kind'],r['date'],'sent',datetime.now(timezone.utc).isoformat()))
            print('SENT:',r['kind'],r['date'])
        except Exception as e:print('ERROR:',type(e).__name__,str(e)[:180])
