from probe_surom1085 import run_script
from prepare_jump1098 import OUT as PRIOR,ROOT
from pathlib import Path
OUT=PRIOR.with_name("nes-cart1099")
GAMES={"san":"Namco Sangokushi (K).nes","you":"Youkai Douchuuki (J).nes"}
def path(key):return Path.home()/"Downloads/test"/GAMES[key]
if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    for k in GAMES:run_script(k,path(k),"namco1099",OUT)
