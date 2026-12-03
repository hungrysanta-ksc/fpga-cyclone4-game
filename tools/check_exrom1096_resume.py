from prepare_exrom1096 import OUT
import check_cart1090 as c
from probe_exrom1086 import games
import json
result={}
for game,f in list(games().items())+[('voyage',next(c.FOLDER.glob("Daikoukai*.nes")))]:
 if game=='jump2':continue
 raw=f.read_bytes()
 board=0x8c if game=='voyage' else 0x90
 total=len(raw)-16
 if board==0x8c:assert c.debug_crc(raw,OUT,board)==1
 p=c.run(board,OUT,1,raw=raw,image='/sd2snes/nes-'+('ex5' if board==0x8c else 'ex5w')+'.bi3',expected_prg_bytes=raw[4]*16384,slot_replies=(bytes([board,0x82,0])+total.to_bytes(3,'big'),)*2)
 print(game,p,flush=True)
 result[game]=p
(OUT/'resume.json').write_text(json.dumps(result,indent=2)+'\n')
