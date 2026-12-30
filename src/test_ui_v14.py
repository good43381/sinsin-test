"""v14 UI: grey disabled buttons, bars only when needed, and the wheel never changes a list box."""
import unittest
from combine import combined
ctx={"__name__":"ui_v14"}
exec(combined(),ctx)

class Widgets(unittest.TestCase):
    def setUp(self):
        tk=ctx["_ds_tk"]
        try:self.root=tk.Tk()
        except Exception as exc:self.skipTest("no display: %s"%exc)
        self.addCleanup(self.root.destroy)
        self.root.withdraw();ctx["_ui_style"](self.root)
    def test_disabled_colour(self):
        b=ctx["_ui_button"](self.root,"저장",lambda:None,"primary");on=str(b.cget("bg"))
        b.configure(state="disabled");self.assertEqual(str(b.cget("bg")),ctx["_UI_OFF"])
        b["state"]="normal";self.assertEqual(str(b.cget("bg")),on)
        b.config({"state":"disabled"});self.assertEqual((str(b.cget("bg")),str(b.cget("state"))),(ctx["_UI_OFF"],"disabled"))
        s=ctx["_ui_button"](self.root,"보통",lambda:None,"soft");s.configure(bg="#E4F2EF");s.configure(state="disabled")
        self.assertEqual(str(s.cget("bg")),"#E4F2EF")                       # the other kinds keep their colour
    def test_fixed_words(self):
        b=ctx["_ui_button"](self.root,"전체 테스트",lambda:None);b.words={"COM1~COM10 전체 테스트":"전체 테스트"}
        b.configure(state="normal",text="COM1~COM10 전체 테스트");self.assertEqual(b.cget("text"),"전체 테스트")
        b.configure(text="전체 테스트 진행 중...");self.assertEqual(b.cget("text"),"전체 테스트 진행 중...")
    def test_wheel_keeps_the_value(self):
        for seq in ("<MouseWheel>","<Button-4>","<Button-5>"):self.assertFalse(self.root.bind_class("TCombobox",seq),seq)
        self.assertTrue(self.root.bind_class("TCombobox","<Down>"))         # the keyboard still works
    def test_bar_only_when_needed(self):
        self.root.deiconify();self.root.geometry("300x200")
        panel,t=ctx["_ui_table"](self.root,[("a","항목",100,True,"w")]);panel.pack(fill="both",expand=True)
        bar=[w for w in panel.winfo_children() if w.winfo_class()=="TScrollbar"][0]
        self.root.update();self.assertFalse(bar.winfo_ismapped())
        for i in range(60):t.insert("","end",values=(i,))
        self.root.update();self.assertTrue(bar.winfo_ismapped())
        t.delete(*t.get_children()[3:]);self.root.update();self.assertFalse(bar.winfo_ismapped())

if __name__=="__main__":unittest.main()
