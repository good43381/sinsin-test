import tkinter as tk
from tkinter import ttk
import touch_addon as t
from time import sleep
records=[
    (r"USB\VID_0457&PID_15C3\AB","SiS USB Controller","",r"USB\VID_0457&PID_15C3",""),
    (r"HID\VID_0457&PID_15C3&MI_00\AB","HID-compliant touch screen","","","HID_DEVICE_UP:000D_U:0004"),
    (r"USB\VID_32D7&PID_0001\AB","ACDC Controller","","",""),
    (r"USB\VID_0EEF&PID_0002\AB","eGalax Controller","","",""),
    (r"HID\VID_9999&PID_1234\AB","HID-compliant touch screen","","","HID_DEVICE_UP:000D_U:0004"),
    (r"USB\VID_2222&PID_2222\AB","Unrelated USB","keyboard","",""),
]
data=t._tp_detect(records)
assert len(data)==4, data
assert {r["vid"] for r in data}=={"0457","32D7","0EEF","9999"}
assert len(next(r for r in data if r["vid"]=="0457")["instances"])==2
assert next(r for r in data if r["vid"]=="0457")["utility"]=="SISTouchUtility-3.0.1.5ESQ-windows-installer_20221012"
# Exercise using the actual Tk widgets, mock Windows hardware enumeration.
t._tp_enumerate=lambda:data
root=tk.Tk()
root.title("프린터 테스트 (모의 화면)")
root.geometry("610x600")
frame=ttk.Frame(root,padding=12)
frame.pack(fill="both",expand=True)
ttk.Label(frame,text="기존 프린터 테스트 화면").pack(anchor="w")
m=t._TP_Manager(root)
m.open()
for _ in range(10):
    root.update()
    sleep(.05)
assert len(m.tree.get_children())==4
m.tree.selection_set("0")
m.detail()
assert "권장 프로그램" in m.info.get("1.0","end")
m.copy()
assert "VID:" in m.dialog.clipboard_get()
m.start()
f=m.full
root.update()
f.window.geometry("1280x800+0+0")
root.update()
# Stationary: current marker stays until release; circle trace remains.
f.begin("x",250,250)
assert len(f.contacts)==1 and len(f.canvas.find_withtag("active"))==3 and len(f.canvas.find_withtag("trace"))==1
root.update()
sleep(.05)
assert len(f.canvas.find_withtag("active"))==3
f.end("x",250,250)
assert len(f.canvas.find_withtag("active"))==0 and len(f.canvas.find_withtag("trace"))==1
# Drag paths are lines and maintain a live marker, separate contacts not joined.
f.begin("a",400,300)
f.move("a",450,350)
f.move("a",500,400)
assert len(f.contacts)==1 and len(f.canvas.find_withtag("active"))==3
assert len(f.canvas.find_withtag("trace"))==3
f.begin("b",600,350)
f.move("b",650,400)
assert len(f.contacts)==2 and len(f.canvas.find_withtag("active"))==6
f.end("a",500,400)
f.end("b",650,400)
assert not f.contacts and len(f.canvas.find_withtag("trace"))==4
f.move_menu()
assert f.menu_bottom
f.reset()
assert not f.canvas.find_withtag("trace") and not f.canvas.find_withtag("active") and f.count==0
f.close()
root.destroy()
print("PASS: device grouping/unknown detection; actual Tk dialog, clipboard, grid, stationary tap/hold, trace, concurrent markers, menu relocation, reset, close.")
