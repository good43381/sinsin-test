from pathlib import Path
import re
HERE=Path(__file__).resolve().parent
DATA=HERE.parent/"data"/"devices.json"
def combined():
    addition=(HERE/"touch_addon.py").read_text(encoding="utf-8")
    data=re.search(r"PhotoImage\(data='([^']+)'",addition).group(1)
    text=addition+"\n_UI_ICON_B64 = "+repr(data)+"\n"
    # v7: equipment rows come from data/devices.json; this copy is the built-in fallback.
    text+="\n_DI_BUILTIN_JSON = "+repr(DATA.read_text(encoding="utf-8"))+"\n"
    for n in ("disk_view","disk_safety","ui_shared","fastprint","devmgr","netinfo","netscan","device_data","device_id","usb_check","disk_check","tabs","prn_io","custport","sewoo_net","logo","prn_set","device_tab","disk_tab","cache_scope","cleanup","batch_temp","batch_ui","clean_tab","updater","shell"):
        text+="\n"+(HERE/(n+".py")).read_text(encoding="utf-8")+"\n"
    compile(text,"sinsin_app.py","exec")
    return text
