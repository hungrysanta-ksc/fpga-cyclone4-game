# SPDX-License-Identifier: MIT
"""Replay the linked driver and verify prior CPU / shared module results."""
import json

from run_nes_input_arm1192 import Receiver
import report_nes_resident1245 as rep


def check():
    original=Receiver.__init__
    old=rep.ARM
    work=rep.P/"nes-window1246"

    def aliases(self,elf):
        original(self,elf)
        for k,v in list(self.symbols.items()):
            if ".lto_priv." in k:
                self.symbols.setdefault(k.split(".lto_priv.")[0],v)

    try:
        Receiver.__init__=aliases
        rep.ARM=work/"link11/candidate"
        data=dict(driver=rep.driver(),normal=rep.normal(),shared=rep.shared())
        (work/"timing.json").write_text(json.dumps(data,indent=2))
    finally:
        Receiver.__init__=original
        rep.ARM=old


if __name__=="__main__":
    check()
