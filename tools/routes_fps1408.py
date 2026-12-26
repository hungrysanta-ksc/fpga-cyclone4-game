# SPDX-License-Identifier: MIT
"""Compare the linked targets and reject damaged ROM sizes before ROM start."""
from zipfile import ZipFile
import json
from check_surom1085 import Machine,fat16,classify
from check_boards1317 import routes
from check_fps1408 import GAMES,rom,run
from play_fps1408 import OLD,OUT

def verify(arm,mode):
    base=OLD/'lazy'
    pair=[Machine(r/mode/'link/src',fat16()) for r in (base,arm)]
    def flags(machine,i,batt):
        machine.u.mem_write(machine.sym['nes_board_id'],bytes([i]))
        machine.u.mem_write(machine.sym['nes_cart_battery'],bytes([batt]))
        return tuple(machine.call(f) for f in ('nes_no_battery','nes_pattern_ram','nes_checkpoint_available'))
    for chip in range(256):
        for batt in (0,2):
            old,new=[flags(m,chip,batt) for m in pair]
            if 0xba<=chip<=0xbd:
                assert not old[2] and new==(0,int(chip!=0xbc),1)
            else:assert old==new
    with ZipFile(OLD/f'handoff/NES-1407-{mode.upper()}-SD-ROOT.zip') as z:
        installed=set(json.loads(z.read('manifest.json'))['files'])
    installed.update('nes-'+name+'.bi3' for _,name,_ in GAMES.values())
    stats=routes(arm,mode,installed,baseline=base,replacements={})
    print(mode,stats,flush=True)
    stats['configuration_flags']=512
    stats['new_profiles']={}
    for key,(board,name,_) in GAMES.items():
        raw=rom(key).read_bytes()
        image='/sd2snes/nes-'+name+'.bi3'
        prev,new=[classify(m,raw[:16],len(raw)) for m in pair]
        assert new==board and prev==(board if key=='jump' else 0),(key,prev,new)
        assert classify(pair[1],raw[:16],len(raw)-1)==0
        if mode=='release':
            result=run(board,arm,1,raw=raw,image=image,installed=installed-{image.split('/')[-1]})
            assert result['rejected_before_start']
            arg='wrong_fcg_id' if key=='jump' else 'wrong_direct_id'
            result=run(board,arm,1,raw=raw,image=image,**{arg:'initial'})
            assert result['rejected_before_start']
            result=run(board,arm,1,raw=raw,image=image,**{arg:'bound'})
            assert result['held_reset']
        stats['new_profiles'][key]=[prev,new]
        print('PASS',mode,key,flush=True)
    return stats
if __name__=='__main__':
    results={m:verify(OUT/'arm03',m) for m in ('debug','release')}
    (OUT/'routes.json').write_text(json.dumps(results,indent=2))
