import json
import threading
import unittest
import urllib.request
from api_server import AnalyticsStore, make_server


class TestAnalyticsAPI(unittest.TestCase):
    def setUp(self):
        self.srv = make_server(AnalyticsStore(':memory:'), port=0)
        self.port = self.srv.server_address[1]
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def test_orders_and_sql_metrics(self):
        base = f'http://127.0.0.1:{self.port}'
        m1 = json.loads(urllib.request.urlopen(f'{base}/api/metrics').read())
        self.assertEqual(m1['paid_revenue'], 91500)
        req = urllib.request.Request(
            f'{base}/api/orders',
            data=json.dumps({'client': 'Test Corp', 'channel': 'Telegram', 'amount': 20000}).encode(),
            method='POST',
        )
        created = json.loads(urllib.request.urlopen(req).read())
        self.assertTrue(created['ok'])
        m2 = json.loads(urllib.request.urlopen(f'{base}/api/metrics').read())
        self.assertEqual(m2['paid_revenue'], 111500)
        self.assertEqual(m2['total_orders'], 5)


if __name__ == '__main__':
    unittest.main()
