import unittest
from unittest.mock import patch
from daily_email import *
from monitor import rules

class Delivery(unittest.TestCase):
    @patch.dict(os.environ,{'EMAIL_PASSWORD':'test-only'})
    @patch('daily_email.smtplib.SMTP_SSL')
    def test_send(self,server):
        now=today()
        data={r[0]:pd.Series([r[2]],index=[now]) for r in rules}
        data['S&P 500']=pd.Series([7000],index=[now])
        for missing in [False,True]:
            if missing: data['MOVE']=pd.Series(dtype=float)
            df=table(data,now)
            h=history(data,now)
            send(df,h,report(df,h).to_csv(index=False))
            call=server.return_value.__enter__.return_value.send_message.call_args
            self.assertEqual(call.kwargs['to_addrs'],[ADDRESS])
            msg=call.args[0]
            self.assertIn('Incomplete data' if missing else '50.0/100',msg['Subject'])
            self.assertEqual(msg.get_body(('html',)).get_content().count('<tr>'),10)
            self.assertEqual(next(msg.iter_attachments()).get_filename(),'daily.csv')
