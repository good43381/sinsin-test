"""v14: 장비 목록 detail window text, and 출처 without the parts that quote the user."""
import unittest
from combine import combined
ctx={"__name__":"device_v14"}
exec(combined(),ctx)

class Source(unittest.TestCase):
    def test_hides_user_words(self):
        f=ctx["_di_source"]
        self.assertEqual(f("사용자 장비 실측 (2026-12-18, 'PC 정보 복사' 결과); 이름은 사용자 말 '빅솔론 키오스크', 모델명은 사용자 말 'K1키오스크'"),
                         "사용자 장비 실측 (2026-12-18, 'PC 정보 복사' 결과)")
        self.assertEqual(f("https://imupos.com/a/ (탭); 사용자 장비 실측 (2026-12-18); 모델명은 사용자 확인 (2026-12-18: N-250)"),
                         "https://imupos.com/a/ (탭); 사용자 장비 실측 (2026-12-18)")
        self.assertEqual(f(""),"")
        for m in ctx["_DI_MODELS"]:
            self.assertNotIn("사용자 말",f(m["source"]))
            self.assertNotIn("사용자 말",ctx["_di_detail"](m))
            self.assertTrue(f(m["source"]),m["name"])          # every measured unit still says where it came from

class Detail(unittest.TestCase):
    def test_k1(self):
        m=[m for m in ctx["_DI_MODELS"] if m["name"]=="K1 키오스크" or "K1" in m["name"]][0]
        t=ctx["_di_detail"](m)
        self.assertTrue(t.startswith(m["maker"]+" "+m["name"]),t)
        self.assertIn("판정: 확인",t);self.assertIn("확인 조건",t);self.assertIn("BIOS 날짜: 04/11/2023",t)
        self.assertIn("메모\n실측 장비",t);self.assertIn("출처\n사용자 장비 실측",t)
    def test_all(self):
        for m in ctx["_DI_MODELS"]:
            t=ctx["_di_detail"](m)
            self.assertIn("종류: "+m["kind"],t)
            if m["com"]:self.assertIn("COM 포트: %d개"%m["com"],t)

if __name__=="__main__":unittest.main()
