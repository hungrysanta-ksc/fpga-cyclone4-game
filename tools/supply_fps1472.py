# SPDX-License-Identifier: MIT
from rtl_fps1472 import BASE,OUT
from test_fps1427 import stress,pins
from test_cart1102 import run
from test_boards1311 import change
from test_fme1103 import seed
from nes_library1458 import rom,save
from shutil import copytree
import re,json

def supply(k,variant):
    bat=k=='f7u'
    if bat:
        state=seed('bat1600',OUT=OUT/'bat',frame_no=1600)
        state[20]&=~8
        crc=0x15f9a645
    else:
        state=save(0x871fd397,1,4).read_bytes()[36:]
        crc=0x871fd397
    def akuma(tb):
        tb=change(tb,'if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");',
            'if($isunknown(resume_fetch[0]))$fatal(1,"unknown fetch");')
        # This board uses the pre-cart-ready core wrapper. The ROM bus
        # monitor still compares every sampled CPU and PPU read.
        tb=change(tb,'.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),','')
        # VRC6 shifts each verified byte directly into the shared word
        # register. A parallel assignment alone omits RAM and palette data.
        tb=change(tb,' nes_probe core(',''' bit push;
 logic [7:0] restore_byte;
 always @(negedge clk)begin
   push=rnw && reply_delay>=2 && reply_delay<=9;
   if(push)restore_byte=get[8*(9-reply_delay)+:8];
 end
 nes_probe core(.state_push(push),.state_byte(restore_byte),''')
        tb=change(tb,'reply_delay=1+(idx%7);','reply_delay=10+(idx%7);')
        tb=change(tb,'.stream_read(get)', '.stream_read(put)')
        tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
        return tb
    result={}
    for label,phase in [('prior',1),('new1',1),('new2',2)]:
        root=OUT/k/label
        src=(BASE/('active' if bat else 'hit') if label=='prior' else OUT/variant)/k
        copytree(src,root/k,dirs_exist_ok=True)
        def adapt(tb):
            if bat:
                for unit in ('nes_probe core(', 'nes_rom_early service('):
                    assert tb.count(unit)==1
                    tb=tb.replace(unit,unit+".fm_small(1'b1),")
                tb=tb.replace('%d %h %h %h %h','%d %b %h %h %h')
            else:tb=akuma(tb)
            tb=stress(phase,17)(tb)
            (root/'bench.sv').write_text(tb)
            return tb
        if not (root/'scene-slots.txt').exists():run('scene',OUT=root,GAMES={'scene':(k,crc)},CARTS={k:(0xa6,17,17,0) if bat else (0x8d,18,17,0)},
            seed=lambda _:state,rom=lambda _:rom(crc),buttons=0,record_trace=True,
            pins_only=True,adapt=adapt,extra_output='slots.txt')
        raw=(root/'scene-vsim.log').read_text(errors='replace')
        vals=map(int,re.findall(r'^# FILL clocks=(\d+) grants=(\d+) replies=(\d+) visible=(\d+)',raw,re.M)[0])
        t=dict(zip(('clocks','grants','replies','visible'),vals))
        spans=[list(map(int,row.split())) for row in (root/'scene-slots.txt').read_text().splitlines()]
        assert len(spans)==t['replies'] and t['replies']<=t['grants']<=t['replies']+1
        assert all(0<=a<b<=a+7 for a,b in spans)
        t['max_latency']=max(b-a for a,b in spans)
        if label!='prior':
            t.update(pins('scene',root,OUT/k/'prior'))
            assert t['visible']>0 and t['replies']>result['prior']['replies']
        result[label]=t
        print(k,label,t,flush=True)
    (OUT/k/'results.json').write_text(json.dumps(result,indent=2))
