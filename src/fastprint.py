"""Dedicated single-speed printer test, independent of the five-speed loop."""
def _ui_send_9600(port,payload):
    if port not in tuple("COM"+str(n) for n in range(1,11)):raise ValueError("지원하지 않는 COM 포트입니다.")
    if not payload:raise ValueError("출력 데이터가 없습니다.")
    import serial as wire
    with wire.Serial(port=port,baudrate=9600,bytesize=wire.EIGHTBITS,parity=wire.PARITY_NONE,
                     stopbits=wire.STOPBITS_ONE,timeout=0.5,write_timeout=1.5) as dev:
        dev.reset_output_buffer()
        if dev.write(payload)!=len(payload):raise OSError("일부 데이터만 전송되었습니다.")
        dev.flush()
    return port

class _UIQuickPrint:
    def quick_controls(self,locked):
        for b in [*self.speed_buttons.values(),*self.buttons.values(),self.renew]+([self.custombtn] if hasattr(self,"custombtn") else []):
            b.configure(state="disabled" if locked else "normal")
        box=getattr(self,"speedbox",None)            # v14: the 포트 지정 speed box (off for a printer driver)
        if box is not None:
            box.configure(state="disabled" if locked or self.custom_target.get("kind")!="com" else "readonly")
    def normal_print(self,command):
        if self.root.is_testing or self.fastjob:return
        command()
        if self.root.is_testing:
            self.quick_controls(True)
            self.root.after(110,self.normal_done)
    def normal_done(self):
        if self.root.is_testing:
            self.root.after(110,self.normal_done)
        else:self.quick_controls(False)
    def test_9600(self,port):
        r=self.root
        if r.is_testing or self.fastjob or port not in self.speed_buttons:return
        r.selected_port.set(port)
        drawer=bool(r.open_cash_drawer.get())
        try:payload=r.make_payload(port,9600,drawer)
        except Exception as ex:
            r.status_text.set("테스트 영수증을 준비하지 못했습니다.")
            r.result_text.set(str(ex))
            return
        r.is_testing=True
        self.quick_controls(True)
        for b in (self.test,self.all,self.iptest,self.drawer):b.configure(state="disabled")
        self.speed_buttons[port].configure(text="전송 중")
        r.status_text.set(port+"  ·  9600 bps로 테스트 영수증 1장을 전송합니다.")
        r.result_text.set(port+"  ·  9600 bps   전송 중…")
        self.fastjob=_DSWork(lambda stop:_ui_send_9600(port,payload))
        def done():
            if not self.fastjob.done.is_set():
                r.after(50,done)
                return
            job,self.fastjob=self.fastjob,None
            r.is_testing=False
            self.quick_controls(False)
            for b in (self.test,self.all,self.iptest,self.drawer):b.configure(state="normal")
            self.speed_buttons[port].configure(text="9600")
            if job.error or job.value!=port:
                r.mark_port_failed(port)
                r.status_text.set("포트 연결과 다른 프로그램의 사용 여부를 확인해 주세요.")
                r.result_text.set(port+"  ·  9600 bps   전송 실패\n"+(job.error or "전송이 중지되었습니다."))
            else:
                r.mark_port_success(port)
                r.status_text.set("프린터에서 영수증이 정상적으로 나왔는지 확인해 주세요.")
                r.result_text.set(port+"  ·  9600 bps   전송 성공"+("   ·   금전함 신호 포함" if drawer else ""))
        r.after(40,done)
