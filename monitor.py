import pandas as pd
import requests, io, os, json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

def today():
    return pd.Timestamp(datetime.now(ZoneInfo('America/New_York')).date())

ids='WRBWFRBL WDTGAL WALCL RPONTTLD RRPONTSYD SOFR IORB BAMLH0A0HYM2 VIXCLS SP500'.split()
def fetch(k):
    try:
        if k in ('MOVE','GSPC'):
            r=requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/%5E{k}?range=2y&interval=1d',headers={'User-Agent':'Mozilla/5.0'},timeout=12)
            r.raise_for_status()
            a=r.json()['chart']['result'][0]
            s=pd.Series(a['indicators']['quote'][0]['close'],index=pd.to_datetime(a['timestamp'],unit='s').normalize())
        else:
            key=os.getenv('FRED_API_KEY')
            if key:
                r=requests.get('https://api.stlouisfed.org/fred/series/observations',params=dict(series_id=k,api_key=key,file_type='json',observation_start=str((today()-pd.Timedelta(days=800)).date())),timeout=15)
                r.raise_for_status()
                a=pd.DataFrame(r.json()['observations'])
                s=a.set_index('date').value
            else:
                r=requests.get('https://fred.stlouisfed.org/graph/fredgraph.csv?id='+k,timeout=15)
                r.raise_for_status()
                s=pd.read_csv(io.BytesIO(r.content),index_col=0)[k]
        s.index=pd.to_datetime(s.index)
        s=s[~s.index.duplicated(keep="last")]
        return pd.to_numeric(s,errors='coerce').dropna().sort_index().loc[:today()].tail(540)
    except Exception:
        return pd.Series(dtype=float)

def load():
    keys=ids+['MOVE','GSPC']
    with ThreadPoolExecutor(6) as pool:
        return dict(zip(keys,pool.map(fetch,keys)))

# Label, units, watch, stress, direction of worsening, weekly
rules=[
('SOFR − IORB','bp',5,15,1,False),
('High-yield spread','bp',350,500,1,False),
('Fed overnight repo¹','$B',1,20,1,False),
('Bank reserves','$B',3000,2700,-1,True),
('VIX','pts',20,30,1,False),
('MOVE','pts',100,130,1,False),
('S&P vs 200-day SMA','%',0,-5,-1,False),
('Treasury cash · 1w change','$B',50,100,1,True),
('Net liquidity · 1w change','$B',-50,-100,-1,True),
('Reverse repo buffer','$B',100,10,-1,False)]
def build(d):
    sp=d['SP500']
    if len(d['GSPC'])>=200 and (sp.empty or d['GSPC'].index[-1]>sp.index[-1]): sp=d['GSPC']
    net=(d['WALCL']-d['WDTGAL'])/1000-d['RRPONTSYD']
    net=net.dropna()
    def week(s):
        return s.diff().where(s.index.to_series().diff()==pd.Timedelta(days=7))
    series=[(d['SOFR']-d['IORB'])*100,d['BAMLH0A0HYM2']*100,d['RPONTTLD'],d['WRBWFRBL']/1000,d['VIXCLS'],d['MOVE'],100*(sp/sp.rolling(200).mean()-1),week(d['WDTGAL']/1000),week(net),d['RRPONTSYD']]
    out={r[0]:s.dropna().round(5) for r,s in zip(rules,series)}
    out.update({'Treasury cash ($B)':d['WDTGAL']/1000,'Net liquidity ($B)':net,'S&P 500':sp,'200-day SMA':sp.rolling(200).mean().dropna(),'SOFR (%)':d['SOFR'],'IORB (%)':d['IORB']})
    return out

def status(s,r,now):
    if s.empty: return 'Unavailable'
    if (now-s.index[-1]).days>(12 if r[5] else 5): return 'Stale'
    x=s.iloc[-1]*r[4]
    return 'High' if x>=r[3]*r[4] else 'Watch' if x>=r[2]*r[4] else 'Normal'

def table(data,now):
    rows=[]
    for r in rules:
        n,u,w,h,sign,weekly=r
        s=data[n]
        val=day=delta='—'
        if len(s):
            val=f'{s.iloc[-1]:,.2f} {u}'
            day=str(s.index[-1].date())
            prev=s.loc[:s.index[-1]-pd.Timedelta(days=7)]
            if len(prev) and (s.index[-1]-prev.index[-1]).days<=11:
                delta=f'{s.iloc[-1]-prev.iloc[-1]:+,.2f}'
        op='≥' if sign>0 else '≤'
        rows.append([n,status(s,r,now),val,delta,day,'Weekly' if weekly else 'Daily',f'{op} {w}',f'{op} {h}'])
    df=pd.DataFrame(rows,columns=['Indicator','Risk','Latest','Δ 7d','As of','Cadence','Watch','High'])

    df['Weight %']=df.Indicator.map(weights)
    df['Points']=df['Weight %']*df.Risk.map({'Normal':0,'Watch':0.5,'High':1})
    return df

weights=dict(zip([r[0] for r in rules],[15,15,10,20,5,10,5,5,10,5],strict=True))
assert sum(weights.values())==100
bands=[(90,'Crisis conditions'),(75,'Severe liquidity stress'),(60,'Liquidity squeeze'),
       (40,'Elevated risk'),(20,'Stable'),(0,'Comfortable')]

def band(x):
    return next((label for floor,label in bands if x>=floor),'Incomplete')

def history(data,now):
    dates=pd.date_range(end=now,periods=365,name='Date')
    points={}
    for name,unit,w,h,sign,weekly in rules:
        s=data[name]
        if s.empty:
            points[name]=pd.Series(index=dates,dtype=float)
            continue
        x=s.reindex(dates,method='ffill',tolerance=pd.Timedelta(days=12 if weekly else 5))*sign
        points[name]=((x>=w*sign).astype(float)+(x>=h*sign).astype(float)).where(x.notna())*weights[name]/2
    frame=pd.DataFrame(points)
    result=pd.DataFrame({'LSI':frame.sum(axis=1,min_count=len(weights)),
                         'Coverage %':frame.notna().mul(pd.Series(weights)).sum(axis=1)})
    result['S&P 500']=data['S&P 500'].reindex(dates)
    result['Band']=result.LSI.map(band)
    return result

def summary(hist):
    x=hist.LSI
    return {'LSI':x.iloc[-1],'7d change':x.iloc[-1]-x.iloc[-8],
            '30d change':x.iloc[-1]-x.iloc[-31],'90d peak':x.tail(90).max()}

def report(df,hist):
    return df.assign(**summary(hist),Band=hist.Band.iloc[-1],Date=str(hist.index[-1].date()))

if __name__=='__main__':
    data=build(load())
    now=today()
    hist=history(data,now)
    hist.to_csv('history.csv')
    df=report(table(data,now),hist)
    print(df.to_string(index=False))
    df.to_csv('daily.csv',index=False)
    if df.Risk.isin(['Unavailable','Stale']).any(): raise SystemExit(1)
