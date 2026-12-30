# SPDX-License-Identifier: MIT
"""Use only under the temporary FLOAT wrapper."""
from board_cart1452 import OUT,JAPAN
from guard_fps1438 import TB
from loader_cart1102 import run
from spi_fps1414 import run as spi
from test_cart1153 import boot
from pathlib import Path
from shutil import copytree
import sys,traceback

def loader(root):
    def adapt(tb):
        return tb.replace("restart();packet('h60,0,2+fast);","""restart();packet('h65,0,0);
   if(rx[1]!==8'hca || spi_failed)$fatal(1,"initial profile");
   packet('h60,0,2+fast);""")
    boot(root=root,name='jbk',profile=0xc8,size=1048576,adapt_boot=adapt)
    print('PASS boot',root.name)

def main():
    root=OUT/'jbr'/(sys.argv[1] if len(sys.argv)>1 else 'trial02')
    base=OUT/'controls'
    copytree(JAPAN,base/'jbr',dirs_exist_ok=True)
    def mask():
        log=run('receipt',root/'jbk','receipt',TB,'nes_chr_snapshot',OUT=root)
        assert 'PASS dirty coverage' in log
        print('PASS receipt')
    failed=[]
    for key,fn in [('receipt',mask),('boot',lambda:loader(root)),('jbk',lambda:spi(root.name,family='jbk',base=root.parent)),('jbr',lambda:spi(base.name,family='jbr',base=OUT))]:
        try:fn()
        except Exception:
            traceback.print_exc()
            failed.append(key)
    if failed:raise SystemExit(str(failed))
if __name__=='__main__':main()
