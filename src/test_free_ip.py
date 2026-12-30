"""v14 사용 가능한 IP 찾기: last number 190..200 of this PC's networks, only those nobody answers on."""
import os, unittest
from combine import combined
ctx={"__name__":"free_ip_v14"}
exec(combined(),ctx)
free=ctx["_sw_free_ips"]

class FreeIp(unittest.TestCase):
    def test_range_and_answers(self):
        asked=[]
        def probe(ip):asked.append(ip);return ip.endswith((".190",".195"))
        got,gates,pres=free([("LAN","172.30.1.20","172.30.1.254")],probe)
        self.assertEqual(sorted(asked),["172.30.1.%d"%n for n in range(190,201)])
        self.assertEqual(got,["172.30.1.%d"%n for n in (191,192,193,194,196,197,198,199,200)])
        self.assertEqual((pres,gates["172.30.1.191"]),(["172.30.1"],"172.30.1.254"))
    def test_own_and_router_are_never_offered(self):
        got,_,_=free([("LAN","192.168.0.193","192.168.0.200")],lambda ip:False)
        self.assertNotIn("192.168.0.193",got);self.assertNotIn("192.168.0.200",got);self.assertEqual(len(got),9)
    def test_networks(self):
        rows=[("가상","172.20.0.1",""),("LAN","192.168.0.5","192.168.0.1"),("Wi-Fi","10.0.0.5","10.0.0.1")]
        self.assertEqual(free(rows,lambda ip:False)[2],["192.168.0","10.0.0"])      # with a router
        self.assertEqual(free(rows[:1],lambda ip:False)[2],["172.20.0"])              # none has one
        self.assertEqual(free([],lambda ip:False),([],{},[]))
    def test_unknown_is_not_free(self):
        rows=[("LAN","192.168.0.5","192.168.0.1")]
        self.assertEqual(free(rows,lambda ip:None if ip.endswith(".191") else False)[0][0:2],["192.168.0.190","192.168.0.192"])
        with self.assertRaises(OSError):free(rows,lambda ip:None)
        def broken(ip):raise OSError("x")
        with self.assertRaises(OSError):free(rows,broken)
    @unittest.skipUnless(os.name=="nt","Windows only")
    def test_real_call_finds_this_pc(self):
        rows=ctx["_ni_ip_list"]()
        if not rows:self.skipTest("no network")
        self.assertIs(ctx["_sw_arp"](rows[0][1]),True)

if __name__=="__main__":unittest.main()
