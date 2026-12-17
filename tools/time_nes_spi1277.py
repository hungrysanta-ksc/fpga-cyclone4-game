# SPDX-License-Identifier: MIT
"""Post-fit internal propagation budget. No board delays or electrical qualification."""
import shutil, subprocess, sys, tempfile
from pathlib import Path
from build_nes_verify1183 import QUARTUS
from stage_nes_hybrid1275 import BOARD
from stage_nes_joint1277 import ROOT

STA="""project_open board
create_timing_netlist -model slow
read_sdc
foreach p {SPI_SCK SPI_MOSI SPI_SS} {
    set_max_delay -from [get_ports $p] -to [all_registers] 15.000
}
set_max_delay -from [all_registers] -to [get_ports SPI_MISO] 25.000
update_timing_netlist
foreach p {SPI_SCK SPI_MOSI SPI_SS} {
    report_timing -setup -from [get_ports $p] -to [all_registers] -npaths 24 -detail full_path -file $p.rpt
}
report_timing -setup -from [all_registers] -to [get_ports SPI_MISO] -npaths 24 -detail full_path -file SPI_MISO.rpt
project_close
"""
def main(dest,board=BOARD):
    if not dest.exists():
        dest.mkdir()
        wd=Path(tempfile.mkdtemp(prefix='nes-spi1277-'))/'board'
        (dest/'work.txt').write_text(str(wd))
        shutil.copytree(board,wd)
        with (dest/'compile.log').open('w') as log:
            subprocess.run([QUARTUS/'quartus_sh.exe','--flow','compile','board'],cwd=wd,
                           stdout=log,stderr=subprocess.STDOUT,check=True)
        shutil.copytree(wd/'output_files',dest/'output_files')
    wd=Path((dest/'work.txt').read_text())
    (wd/'spi.tcl').write_text(STA)
    with (dest/'spi.log').open('w') as log:
        subprocess.run([QUARTUS/'quartus_sta.exe','-t','spi.tcl'],cwd=wd,
                       stdout=log,stderr=subprocess.STDOUT,check=True)
    for port in ['SPI_SCK','SPI_MOSI','SPI_SS','SPI_MISO']:
        shutil.copy(wd/(port+'.rpt'),dest)
if __name__=='__main__':main(ROOT/sys.argv[1])
