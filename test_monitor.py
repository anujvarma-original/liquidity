from monitor import *
import unittest
class Checks(unittest.TestCase):
    def test_rating(self):
        now=pd.Timestamp('2026-12-27')
        for r in rules:
            for x,y in [(r[2],'Watch'),(r[3],'High'),(r[2]-r[4],'Normal')]:
                s=pd.Series([x],index=[now])
                self.assertEqual(status(s,r,now),y)
                self.assertEqual(status(s,r,now+pd.Timedelta(days=13)),'Stale')
        self.assertEqual(status(pd.Series(dtype=float),rules[0],now),'Unavailable')
    def test_math(self):
        ix=pd.date_range('2026-11-01',periods=2,freq='7D')
        d={k:pd.Series([1.,2.],index=ix) for k in ids+['MOVE','GSPC']}
        d['WALCL']*=1000000
        d['WDTGAL']*=1000
        d['SOFR']=d['IORB'].iloc[:1]+0.04
        b=build(d)
        self.assertEqual(b['Net liquidity ($B)'].tolist(),[998,1996])
        self.assertEqual(b[rules[0][0]].tolist(),[4])
        self.assertTrue(b['200-day SMA'].empty)
    def test_index(self):
        now=pd.Timestamp('2026-12-27')
        ix=pd.date_range(end=now,periods=365)
        data={'S&P 500':pd.Series(7000,index=ix)}
        for r,level in zip(rules,[0,1,0,1,0,0,0,2,2,2]):
            data[r[0]]=pd.Series([r[2]-r[4],r[2],r[3]][level],index=ix)
        h=history(data,now)
        self.assertEqual(summary(h),{'LSI':37.5,'7d change':0,'30d change':0,'90d peak':37.5})
        self.assertEqual(table(data,now).Points.sum(),37.5)
        self.assertEqual(band(37.5),'Stable')
        self.assertEqual(band(40),'Elevated risk')
        data['MOVE']=data['MOVE'].iloc[:-6]
        h=history(data,now)
        self.assertTrue(pd.isna(h.LSI.iloc[-1]))
        self.assertEqual(h.LSI.iloc[-2],37.5)
        self.assertEqual(h['Coverage %'].iloc[-1],90)
        data['MOVE']=pd.Series(dtype=float)
        self.assertTrue(history(data,now).LSI.isna().all())
