# SPDX-License-Identifier: MIT
"""Drive the same D0/E1/E0 clock slots with the preaddressed directory."""
import test_nes_gap1228 as prior
from replay_nes_issue1229 import ROOT

ELF=ROOT/"link04/candidate/image.elf"


if __name__=="__main__":
    prior.ROOT=ROOT
    prior.ELF=ELF
    prior.run()
