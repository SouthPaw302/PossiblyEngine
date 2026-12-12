import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from email.message import Message
from tools.gaia_tap import async_csv,same_job
BASE="https://example.org/tap/async"
JOB=BASE+"/42"
def redirect(url):
    h=Message();h["Location"]=url
    return HTTPError(BASE,303,"See Other",h,None)
def response(data):
    m=Mock();m.__enter__=Mock(return_value=m);m.__exit__=Mock(return_value=False);m.read.return_value=data
    return m
class TestTap(unittest.TestCase):
    def test_job(self):
        o=Mock()
        o.open.side_effect=[redirect(JOB),redirect(JOB),response(b"EXECUTING"),response(b"COMPLETED"),response(b'<results xmlns:xlink="http://www.w3.org/1999/xlink"><result xlink:href="'+JOB.encode()+b'/results/result"/></results>'),response(b"source_id,ra\n1,2\n"),response(b"")]
        self.assertEqual(async_csv(BASE.replace("/async","/sync"),"SELECT TOP 1 x",opener=o,sleep=lambda _:None),b"source_id,ra\n1,2\n")
        self.assertEqual(o.open.call_count,7)
    def test_untrusted_redirect(self):
        with self.assertRaises(ValueError):same_job("https://other.example/42",BASE)
    def test_terminal_error(self):
        o=Mock();o.open.side_effect=[redirect(JOB),redirect(JOB),response(b"ERROR"),response(b"")]
        with self.assertRaisesRegex(ValueError,"terminal phase"):async_csv(BASE.replace("/async","/sync"),"SELECT TOP 1 x",opener=o)
