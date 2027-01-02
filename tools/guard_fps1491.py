# SPDX-License-Identifier: MIT
"""Execute bad map packets against the actual 65816 image in Mesen."""
from arm_fps1491 import OUT,copyfile
import column_fps1432 as col
import os,json,subprocess

def check():
    src=OUT/'client-mn41491-fixed'
    lines=(src/'feed.txt').read_text().splitlines()
    result={}
    for case,gen,at,n in [('cold',1,4,60),('second',2,0,62),('odd',3,3,58),('overlap',3,0,64)]:
        dst=OUT/('reject-'+case)
        dst.mkdir(exist_ok=True)
        feed=lines.copy()
        i=next(i for i,l in enumerate(feed) if l.startswith('0202') and int.from_bytes(bytes.fromhex(l)[8:10],'little')==gen)
        p=bytearray.fromhex(feed[i])[:16]
        p[10:14]=at.to_bytes(2,'little')+n.to_bytes(2,'little')
        feed[i]=(p+bytes(n)).hex()+' '
        if case=='overlap':
            p[2]+=1
            feed[i+1]=(p+bytes(n)).hex()+' '
            i+=1
        (dst/'feed.txt').write_text('\n'.join(feed)+'\n',newline='\n')
        lua=(src/'run.lua').read_text()
        lua=lua.replace(lua.splitlines()[1],col.script(dst,case).splitlines()[1])
        (dst/'negative.lua').write_text(lua)
        copyfile(src/'client.sfc',dst/'client.sfc')
        with (dst/'mesen.log').open('wb') as log:
            subprocess.run([col.MESEN,'--testRunner',dst/'negative.lua',dst/'client.sfc','--timeout=45',
                '--doNotSaveSettings','--enableStdout','--snes.disableFrameSkipping=true',
                '--debug.scriptWindow.allowIoOsAccess=true','--debug.scriptWindow.scriptTimeout=30'],
                cwd=dst,stdout=log,stderr=subprocess.STDOUT,timeout=95,check=True,
                env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
                creationflags=subprocess.CREATE_NO_WINDOW)
        events=(dst/'events.csv').read_text().splitlines()
        ack=[bytes.fromhex(l.split(',')[2]) for l in events if ',ack,' in l]
        assert len(ack)==i+1 and ack[-1][0]>=224 and sum(',show,' in l for l in events)==gen-1
        result[case]=ack[-1].hex()
        print(case,result[case],flush=True)
    (OUT/'negative.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':check()
