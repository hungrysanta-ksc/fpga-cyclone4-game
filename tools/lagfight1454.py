# SPDX-License-Identifier: MIT
"""Generation-four Lagrange Point battle: no directional or action input.

Use lagfight1454.py mesen and run lagfight1454.ps1 with the FLOAT wrapper.
Check the native frames and reference with lagfight1454_pins.py. Run
lagfight1454_receiver.py prior prior and lagfight1454_receiver.py candidate
candidate to compare both linked ARM builds on the same 65816 receiver.
Use a different second argument for a fresh receiver evidence directory.
"""
from unittest.mock import patch
import sys
import shutil
import ladder_lag1449 as lad
import test_cart1446 as restore

ROOT=lad.ROOT.parents[1]/'nes-window1454/lagfight'
ROOT.mkdir(exist_ok=True,parents=True)
COUNT=10


def checkpoint():
    num,state=restore.slot('lag','b')
    assert num==4 and state[8:10]==b'\x06\xea'
    return state


def rtl():
    from ladder_lag1449 import scene, DEST
    root,seed,count=ROOT,checkpoint(),COUNT
    base=root/'run'
    shutil.copytree(DEST,base/'lag',dirs_exist_ok=True)
    original=restore.play.run
    def dispatch(k,**opts):
        adapt=opts['adapt']
        def run(tb):
            tb=adapt(tb).replace('reg tracking=0;','').replace(" wire [7:0] buttons=8'h00;", """ reg tracking=0;
 integer nf1449=0;
 wire [7:0] buttons=8'h00;
 integer out1449;
 initial out1449=$fopen("writes.txt","w");
 always @(posedge clk) if(tracking && pw && pa[21:13]==9'h100)
   $fdisplay(out1449,"%d %h %h %h",nf1449,core.scanline,pa[12:0],pd);""")
            assert 'integer nf1449=0;' in tb
            tb=tb.replace('recording=0;complete=1;$fclose(pins_fd);',f"""recording=0; delayed_ce=0; nf1449=nf1449+1;
       $display("FRAME %0d",nf1449); $fflush();
       if(nf1449=={count})begin complete=1;$fclose(pins_fd);$fclose(out1449);end""")
            tb=tb.replace('delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
            # NMI entry is already pending in the hardware state for 1b.
            guard="resume_fetch[0][23:8]!==checkpoint[1][15:0]"
            assert tb.count(guard)==1
            tb=tb.replace(guard,"resume_fetch[0]!==32'h01ea1948")
            return tb.replace('repeat(5200000)','repeat(18000000)')
        return original(k,**dict(opts,pins_only=True,buttons=0,adapt=run,extra_output='writes.txt'))
    with patch.object(scene,'working',lambda _:base),patch.object(scene,'snapshot',lambda _:seed),patch.object(restore.play,'run',dispatch):
        scene.scene('lag','play')
    lad.split(seed,root,count)


def mesen():
    import probe_surom1085 as ref
    ref.ROOT=ROOT
    seed=checkpoint()
    d=ROOT/'tests/nes-functional'
    d.mkdir(exist_ok=True,parents=True)
    # 1b has EA06 on the stack already. The first native fetch is EA19.
    body=lad.story().replace('0xea09','0xea06').replace('0x65','0x48').replace('assert(pc==0xea06 and', 'assert(pc==0xea06);pc=0xea19;assert(')
    lua="""local out=assert(io.open(@OUT@,"wb"))
"""+body+"""
local frame=0
emu.addEventCallback(function() if restored then emu.setInput({},0) end end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if not restored then return end
 frame=frame+1
 local png=emu.takeScreenshot()
 out:write('PICTURE '..frame..' '..#png..' ',png)
 if frame>=180 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (d/'battle.lua').write_text(lua)
    raw=ref.run_script('battle',restore.rom('lag'),'battle',ROOT,disable_db=True,HEX=seed.hex())
    assert raw.startswith(b'PICTURE'),raw[:100]
    for i,png in lad.images(raw):
        (ROOT/f'{i}.png').write_bytes(png)
    print(i)


def trace():
    import probe_surom1085 as ref
    ref.ROOT=ROOT
    seed=checkpoint()
    d=ROOT/'tests/nes-functional'
    lua=(d/'battle.lua').read_text()
    lua=lua.replace('local frame=0','''local frame=0
emu.addMemoryCallback(function(a,v)
 if restored and frame<180 and a~=0x2004 then
   local s=emu.getState()
   out:write(string.format("%d %d %d %04x %02x %04x\\n",frame,s["ppu.scanline"],s["ppu.cycle"],a,v,s["cpu.pc"]))
 end
end,emu.callbackType.write,0x2000,0x2007)
''').replace("out:write('PICTURE '..frame..' '..#png..' ',png)","")
    (d/'trace.lua').write_text(lua)
    raw=ref.run_script('trace',restore.rom('lag'),'trace',ROOT,disable_db=True,HEX=seed.hex())
    (ROOT/'writes-mesen.txt').write_bytes(raw)


if __name__=='__main__':
    if sys.argv[1]=='rtl':rtl()
    elif sys.argv[1]=='mesen':
        mesen()
        trace()
    else:raise SystemExit('expected rtl or mesen')
