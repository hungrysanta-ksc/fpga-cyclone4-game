# SPDX-License-Identifier: MIT
"""Check the backdrop assumption against cropped unassisted demo frames."""
from capture_fps1416 import CAP,OUT,ROM,ref,patch,crc32
from trace_fps1414 import events
from io import BytesIO
from PIL import Image
from collections import Counter
import json
def run():
    f=CAP/'tests/nes-functional/backdrop.lua'
    f.write_text("""
local out=assert(io.open(@OUT@,"wb"))
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 local n=emu.getState().frameCount
 if (n>=649 and n<=669) or (n>=2320 and n<=2335) or (n>=2967 and n<=2990) then
  local image=emu.takeScreenshot()
  out:write(string.pack("<I4I4",n,#image),image)
 end
 if n>=2991 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
""")
    assert crc32(ROM.read_bytes())==0xc50a8304
    with patch.object(ref,'ROOT',CAP):
        data=ref.run_script('blank',ROM,'backdrop',CAP,disable_db=True)
    rows=events((OUT/'reference/demo.trace').read_bytes())
    counts=Counter(n for n,y,x,a,m in rows if a<8192)
    tail=Counter(n for n,y,x,a,m in rows if a<8192 and 229<=y<232)
    out={}
    while data:
        n=int.from_bytes(data[:4],'little')
        size=int.from_bytes(data[4:8],'little')
        image=Image.open(BytesIO(data[8:8+size])).convert('RGB').crop((0,8,256,232))
        data=data[8+size:]
        out[n]=dict(colors=len(image.getcolors(57344)),writes=counts[n],tail=tail[n])
    assert len(out)==61
    for k in (655,2325,2977):assert out[k]['colors']==1 and out[k]['tail']>0
    (OUT/'transitions.json').write_text(json.dumps(out,indent=2))
    print('PASS',[(n,v) for n,v in out.items() if v['writes']])
if __name__=='__main__':run()
