# SPDX-License-Identifier: MIT
"""Use the 32-row DMA receiver paired with LEFT1435 for JBR."""
import json
import shutil
from hashlib import sha256
from prepare_cart1446 import OUT as OLD
from prepare_fps1435 import OUT as VERIFIED, RTL, TREE, OLD as PRE_COLUMN

OUT=OLD.parent/'nes-window1448'
SOURCE=OLD/'jbr/fit/inputs'
BOARD=OUT/'jbr/jbr'
ROM='sink-program.hex'

def program(path):
    return bytes.fromhex((path/ROM).read_text())

def check():
    before,after=program(SOURCE),program(BOARD)
    assert before==program(PRE_COLUMN/TREE) and before!=after
    assert len(after)==len(before)==7168 and after==program(RTL/TREE)
    assert before[5120:0x1a20]==after[5120:0x1a20]
    assert sha256(after).hexdigest()==json.loads((VERIFIED/'column/test04/result.json').read_bytes())['program_sha256']
    def hashes(folder):
        return {f.relative_to(folder):sha256(f.read_bytes()).digest() for f in folder.rglob('*') if f.is_file()}
    a,b=hashes(SOURCE),hashes(BOARD)
    assert a.keys()==b.keys() and [k.as_posix() for k in b if a[k]!=b[k]]==[ROM]
    return dict(old=sha256(before).hexdigest(),new=sha256(after).hexdigest(),inputs=len(a))

if __name__=='__main__':
    shutil.copytree(SOURCE,BOARD,dirs_exist_ok=True)
    shutil.copyfile(RTL/TREE/ROM,BOARD/ROM)
    print(check())
