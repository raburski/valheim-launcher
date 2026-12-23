import runpy,sys,ctypes,os
from pathlib import Path
try:
    sys.dont_write_bytecode=True
    os.chdir(Path(__file__).resolve().parent/'src')
    sys.path.insert(0,os.getcwd())
    runpy.run_path('panel.py',run_name='__main__')
except Exception as e:
    ctypes.windll.user32.MessageBoxW(0,str(e),'Przystań',16)
