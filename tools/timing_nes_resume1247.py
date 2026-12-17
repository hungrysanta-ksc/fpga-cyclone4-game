# SPDX-License-Identifier: MIT
"""Preserve changed SPI issue times. Never treat a prior CPU trace as a new measurement."""
import json
from pathlib import Path
import arm_nes_rows1238 as arm
from run_nes_input_arm1192 import Receiver

W=Path("../probes/nes-window1247")
def collect(W=W,link="link07",fixed_source=False):
    original=Receiver.__init__
    prior=arm.ELF
    def aliases(self,elf):
        original(self,prior if fixed_source and isinstance(self,arm.old.Producer) else elf)
        for k,v in list(self.symbols.items()):
            if ".lto_priv." in k:
                self.symbols.setdefault(k.split(".lto_priv.")[0],v)
    Receiver.__init__=aliases
    result={}
    try:
        for mode in ("normal","retry"):
            for lead in (6,24):
                arm.ELF=prior
                ref=arm.predict(mode,lead)
                arm.ELF=(W/link/"candidate/image.elf").resolve()
                actual=arm.predict(mode,lead)
                assert list(ref)==list(actual)==list(range(970,976))
                delta=[]
                for g in ref:
                    for (a,x),(b,y) in zip(ref[g],actual[g],strict=True):
                        assert a==b
                        delta.append(y-x)
                assert len(delta)==108
                result[f"{mode}{lead}"]=dict(delta=delta,pins=actual)
            assert result[f"{mode}6"]==result[f"{mode}24"]
    finally:
        Receiver.__init__=original
        arm.ELF=prior
    (W/"link-pins.json").write_text(json.dumps(result))

if __name__=="__main__":collect()
