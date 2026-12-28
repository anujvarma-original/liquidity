import altair as alt
from monitor import history,summary,bands,report
import streamlit as st
from monitor import load,build,table,today,ids,datetime,ZoneInfo,pd
st.set_page_config(page_title="Liquidity Is King",layout="wide")
@st.cache_data(ttl=3600,show_spinner="Checking funding, credit and market data…")
def read():
    import os
    try:
        key=st.secrets.get("fred",{}).get("api_key")
        if key: os.environ["FRED_API_KEY"]=key
    except FileNotFoundError:
        pass
    return load(), datetime.now(ZoneInfo("America/New_York")).strftime("%b %d · %H:%M ET")

st.caption("ANUJ VARMA    /    US MARKETS                                     •    LIQUIDITY IS KING")
st.title("Liquidity risk monitor")
if st.sidebar.button("Refresh data"):
    read.clear()
st.sidebar.markdown("**Review rhythm**\n\nCheck funding and credit after each close. Review weekly balances after the Fed publishes H.4.1.")
st.sidebar.caption("Refreshes hourly while open. Observation dates vary. Yahoo quotes can be provisional during trading.")
@st.fragment(run_every="1h")
def dashboard():
    raw,stamp=read()
    data=build(raw)
    now=today()
    df=table(data,now)
    st.caption(f"Last check {stamp}  ·  USD billions unless marked  ·  Thresholds are screening assumptions")
    hist=history(data,now)
    scores=summary(hist)
    label=hist.Band.iloc[-1]
    st.subheader("Liquidity Stress Index  ·  "+label)
    for col,(title,v) in zip(st.columns(4),scores.items()):
        val='—' if pd.isna(v) else (f'{v:+.1f} pts' if 'change' in title else f'{v:.1f} / 100')
        col.metric(title,val,border=True)
    st.caption(f"Current weight covered {hist['Coverage %'].iloc[-1]:.0f}%  ·  Peak based on {hist.LSI.tail(90).count()} of 90 calendar days  ·  Higher scores indicate more stress.")
    if pd.notna(scores['LSI']):
        st.progress(scores['LSI']/100)
    with st.expander("How the score works"):
        st.write("Normal earns zero points, Watch half the weight and High the full weight. See each contribution in the tables. All ten readings must be within the age limits. A missing comparison date produces a blank change.")
        st.write(" · ".join(f"{floor}+ {name}" for floor,name in reversed(bands)))
        st.caption("These are heuristic bands. The labels do not establish a crisis or estimate its probability.")
    days=st.radio("Comparison window",[30,90,180,365],index=1,horizontal=True,format_func=lambda n:f"{n} days")
    frame=hist.tail(days).reset_index()
    if frame.LSI.notna().any():
        def line(field,color,side,scale):
            valid=frame[field].notna()
            source=frame.copy()
            source['segment']=((~valid).cumsum() if field=='LSI' else 0)
            return alt.Chart(source[valid]).mark_line(color=color,strokeWidth=2,point=alt.OverlayMarkDef(size=10)).encode(
                x=alt.X('Date:T',title=None),detail='segment:N',
                y=alt.Y(field+':Q',scale=scale,axis=alt.Axis(orient=side,titleColor=color,grid=side=='left')),
                tooltip=['Date:T',alt.Tooltip(field+':Q',format=',.2f')])
        left=line('LSI','#006B63','left',alt.Scale(domain=[0,100]))
        right=line('S&P 500','#AD5A20','right',alt.Scale(zero=False))
        st.altair_chart((left+right).resolve_scale(y='independent').properties(height=265),width='stretch')
    else:
        st.info("No complete score in this window. Check the data gaps below.")
    st.caption("History uses observation dates and current revisions. Figures may have been published later. Gaps indicate incomplete scores. S&P trend contributes 5% to the index.")
    st.download_button("Export 365-day history",hist.to_csv(),"history.csv","text/csv")
    counts=df.Risk.value_counts()
    for col,key in zip(st.columns(4),['High','Watch','Normal','Data gaps']):
        v=counts.get(key,0) if key!='Data gaps' else df.Risk.isin(['Stale','Unavailable']).sum()
        col.metric(key,str(v),border=True)
    if df.Risk.isin(['Stale','Unavailable']).any():
        st.warning("Coverage incomplete. Stale and missing observations have no risk rating.")
    colors={'High':'#FCE0D9','Watch':'#FFEDBE','Normal':'#D2EFE1'}
    def show(part):
        st.dataframe(part.style.map(lambda v:'background-color:'+colors.get(v,'#E2E7E8')+';color:#18372F;font-weight:bold',subset=['Risk']),hide_index=True,width='stretch')
    st.subheader("Funding & credit")
    show(df.iloc[:3])
    st.caption("¹ Total overnight Fed repo is a proxy for standing facility activity. A single spike can reflect quarter-end demand. Check persistence in the chart.")
    st.subheader("Reserves, volatility & market trend")
    show(df.iloc[3:7])
    st.subheader("Liquidity conditions")
    show(df.iloc[7:])
    st.caption("A thin reverse repo buffer indicates less capacity to absorb issuance. Treasury cash and net liquidity overlap. Counts measure triggered rules, not independent signals or crisis probabilities.")
    from daily_email import render
    st.download_button("Preview email as HTML",render(df,hist)[2],"daily-preview.html","text/html")
    st.download_button("Export risk table",report(df,hist).to_csv(index=False),"liquidity-"+str(today().date())+".csv","text/csv")
    st.subheader("Indicator history")
    a,b=st.columns([3,1])
    name=a.selectbox("Indicator",list(data))
    days=b.selectbox("Calendar days",[30,90,180,365],index=1)
    s=data[name].loc[today()-pd.Timedelta(days=days):]
    if not s.empty:
        st.line_chart(s.rename(name),color="#00776D",height=245)
    else: st.info("No observations in this window.")
    st.subheader("Underlying levels")
    rows=[]
    for n,s in list(data.items())[-6:]:
        if len(s): rows.append([n,f'{s.iloc[-1]:,.2f}',str(s.index[-1].date())])
    st.dataframe(pd.DataFrame(rows,columns=['Series','Level','As of']),hide_index=True,width='stretch')
    with st.expander("Sources and calculations"):
        st.write("Δ 7d compares with the last reading 7–11 days earlier. For weekly change rows this measures the change in that weekly flow. Daily observations over 5 calendar days old and weekly ones over 12 are stale. High takes precedence at each boundary.")
        st.write("Net liquidity proxy = Fed assets − Treasury cash − overnight reverse repo, on matching Wednesdays. SOFR and IORB also use matching dates. High-yield OAS and rate differences are in basis points. S&P distance uses 200 trading observations. Yahoo may supply intraday values.")
        st.markdown(" • ".join(f"[{k}](https://fred.stlouisfed.org/series/{k})" for k in ids))
        st.markdown("[MOVE](https://finance.yahoo.com/quote/%5EMOVE/) · [S&P 500](https://finance.yahoo.com/quote/%5EGSPC/)")
        st.caption("S&P history in use • "+("Yahoo" if data["S&P 500"] is raw["GSPC"] else "FRED"))
dashboard()
st.divider()
st.subheader("Treasury financing scenario  /  Jan–Mar 2027")
st.markdown("[November 2 Treasury estimate](https://home.treasury.gov/news/press-releases/sb0675/) · Static assumptions in $B. Edits last for this session.")
a,b,c=st.columns(3)
debt=a.number_input("Net borrowing",value=800)
start=b.number_input("Opening cash",value=850,min_value=0)
end=c.number_input("Closing cash",value=1000,min_value=0)
a.metric("Borrowing vs Q4 estimate",f"{(debt/618-1):+.1%}")
b.metric("Cash build",f"${end-start:+,}B")
c.metric("Isolated reserve impact",f"${start-end:+,}B")
st.caption("Assumes all other Fed balance sheet items stay fixed. Spending recirculates funds. This scenario does not enter the observed risk counts.")
