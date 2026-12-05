"""Reference gameplay + access trace, without including ROM data in the report."""
from prepare_cart1117 import *
from play_cart1102 import capture
import probe_surom1085 as r
import sys
FRAMES={'moon':1650,'poiz':12000,'kuro':13500}
def reference(key,frame,path=OUT):
    s=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    s=s.replace('local m=emu.memType','''local m=emu.memType
local history={}
for _,mode in ipairs({emu.callbackType.read,emu.callbackType.write}) do
 emu.addMemoryCallback(function(a,v)
  history[#history+1]=string.pack("<I2I2B",frame,a,v)
 end,mode,0x5000,0x5fff)
end''')
    s=s.replace(' bank=v',' history[#history+1]=string.pack("<I2I2B",frame,a,v)\n bank=v')
    s=s.replace('out:close();emu.stop(0)','out:write("BANKTRACE",table.concat(history));out:close();emu.stop(0)')
    if key!='moon':
        s=s.replace(' local dq=@SU@',''' if frame>=300 then
    local t=frame-@MENU@
    if t<0 then
     emu.setInput({a=frame%37<5 and frame<8300 or frame>=8300 and frame%107<6,start=frame<8300 and frame%137<5,down=frame<8300 and frame%151<5 or frame>=8300 and frame%41<8,right=frame>1950 and frame<8300 and frame%134<70},0)
    else
     t=t-@WAIT@
     emu.setInput({down=(t>=30 and t<35) or (t>=50 and t<55) or (t>=70 and t<75),a=t>=100 and t%59<6,right=t>200 and t%140<80},0)
    end
    return
 end
 local dq=@SU@''')
        s=s.replace('@MENU@',str(8390 if key=='poiz' else 9810)).replace('@WAIT@',str(0 if key=='poiz' else 190))
        if key=='kuro':s=s.replace(' or (t>=70 and t<75)','')
    previous=r.ROOT
    try:
        for dest,n in ((path,frame),(path/'following',frame+1)):
            script=dest/'tests/nes-functional/play1102.lua'
            script.parent.mkdir(parents=True,exist_ok=True)
            script.write_text(s if n==frame else s.replace(' local dq=@SU@',f' if frame>={frame} then emu.setInput({{up=true}},0);return end\n local dq=@SU@').replace('if frame>=300 then',f'if frame>=300 and frame<{frame} then'))
            r.ROOT=dest
            capture(key,n,OUT=dest,rom=rom)
    finally:r.ROOT=previous
if __name__=='__main__':
    for k in sys.argv[1:] or FRAMES:reference(k,FRAMES[k])
