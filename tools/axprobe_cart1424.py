# SPDX-License-Identifier: MIT
"""One non-shipping AXD + VRC3 area probe. No ARM image uses this BEGIN code."""
from pathlib import Path
import json
import re
import shutil
import subprocess
import sys
import tempfile

from v73_cart1424 import AXD, OUT, edit

TARGET = OUT/'axprobe/combined'


def check_modes():
    # Each pair shares a mode. Bit zero selects SPI or preloaded PSRAM.
    for arg in range(256):
        old = (arg&0xc2)==2 or (arg&0xf2)==0x42 or arg>>1 in (0x29,0x41)
        vrc = arg>>1==0x2d
        if not old and not vrc:
            continue
        fixed = bool(arg&0xc0)
        config = (8 if arg&128 or not (arg&96) else 0) | (arg>>2 & 7)
        assert (fixed and (config&6)==6)==vrc
        if vrc:
            assert not old and config==6
            # The existing fixed 16 KiB window has WRAM, vertical CIRAM
            # and direct CPU writes when config[0]=0 and config[1]=1.
            assert not (config&9) and config&2


def prepare(dst):
    check_modes()
    shutil.copytree(AXD,dst)
    edit(dst/'board.qsf', ('NUM_PARALLEL_PROCESSORS 4','NUM_PARALLEL_PROCESSORS 2'))
    # Reuse the fixed-profile CDC, START, STOP and immutable BEGIN lock.
    # D2 before the first valid BEGIN, C4 after 5A/5B; all old codes remain.
    edit(dst/'nes_rom_spi.sv',
         ("arg[7:1]==7'h29 || arg[7:1]==7'h41",
          "arg[7:1]==7'h29 || arg[7:1]==7'h41 || arg[7:1]==7'h2d"),
         ("ux_config[2] ? 8'had :", "ux_config[2] ? (ux_config[1] ? 8'hc4 : 8'had) :"))
    edit(dst/'nes_spi_boot.sv',
         ("ux_total=ax_small ? (|ux_config[3:2] ?", "ux_total=ax_small ? ((&ux_config[2:1]) ? 20'h20000 : |ux_config[3:2] ?"))
    # The fixed-profile selector already maps config 6 to unbanked 8 KiB
    # CHR RAM, work RAM and vertical mirroring. Share its page latch too.
    cart = dst/'cart_nrom.sv'
    original = cart.read_text()
    body = Path(__file__).with_name('v73_cart1424.sv').read_text()
    body = body[body.index('reg [15:0] reload_value'):body.index('wire [2:0] bank=')]
    # Keep disk word 33 identical to either shipping board. AXD receives
    # only the old page in byte zero and no new active interrupt source.
    body = body.replace("wire [39:0] image = {1'b0,", "wire [39:0] image = vrc ? {1'b0,")
    body = body.replace("page, counter, reload_value};", "page[2:0], counter, reload_value} : {35'd0,page};")
    body = body.replace('after_ack,page,counter,reload_value}<=39\'d0;', "after_ack,counter,reload_value}<=36'd0;")
    body = body.replace('if(SaveStateBus_load &&', 'if(vrc && SaveStateBus_load &&')
    body = body.replace('after_ack,page,counter,reload_value}<=SaveStateBus_Din[38:0];',
                        'after_ack,counter,reload_value}<={SaveStateBus_Din[38:35],SaveStateBus_Din[31:0]};')
    body = body.replace('if(ce && !paused)', 'if(vrc && ce && !paused)')
    body = body.replace('   7:page<=prg_din[2:0];\n','')
    body = body.replace('assign irq=pending;', 'assign irq=vrc && pending;')
    assert body.count('page')==2 and 'vrc && ce' in body
    edit(cart,
         ('wire fixed_profile=flags[20];',
          'wire fixed_profile=flags[20];\nwire vrc=fixed_profile && (&flags[18:17]);'),
         ('wire [4:0] mask=ax ?', "wire [4:0] mask=vrc ? 5'd7 : ax ?"),
         ('page<=SaveStateBus_Din[4:0]&mask;',
          "page<=vrc ? {2'b00,SaveStateBus_Din[34:32]} : SaveStateBus_Din[4:0]&mask;"),
         ('ce && prg_write && prg_ain[15]',
          'ce && prg_write && prg_ain[15] && (!vrc || (!paused && (&prg_ain[14:12])))'),
         (original[original.index('assign SaveStateBus_Dout='):original.index('wire work_ram=')],body+'\n'),
         ('assign {irq,prg_bus_write', 'assign {prg_bus_write'))
    assert all(f.read_bytes()==(dst/f.name).read_bytes() for f in AXD.glob('*.sdc'))
    assert 'set_global_assignment -name SEED 1\n' in (dst/'board.qsf').read_text()


def measure():
    """One MAP. FIT if neither individual logic count rules out the part."""
    from bind_ff3_constraints1037 import bind
    dst = TARGET.parent/'fit'
    dst.mkdir()
    lite = Path('C:/altera_lite/25.1std/quartus/bin64')
    with tempfile.TemporaryDirectory(prefix='axprobe1424-') as temp:
        work = Path(temp)/'combined'
        shutil.copytree(TARGET,work)
        shutil.copytree(work,dst/'inputs')
        for stage in ('map','fit','sta'):
            with (dst/(stage+'.log')).open('wb') as log:
                attempt = subprocess.run([lite/('quartus_'+stage+'.exe'),'board'],cwd=work,
                                         stdout=log, stderr=subprocess.STDOUT)
            for f in (work/'output_files').glob('board.'+stage+'.*'):
                if f.suffix in ('.summary','.rpt'):
                    shutil.copyfile(f,dst/f.name)
            if attempt.returncode:
                raise SystemExit(stage+' failed; see '+str(dst))
            print(stage,'complete',flush=True)
            if stage=='map':
                report=(dst/'board.map.summary').read_text()
                print(report,flush=True)
                for field in ('Total combinational functions','Dedicated logic registers'):
                    if int(re.search(field+r' : ([0-9,]+)',report)[1].replace(',',''))>15408:
                        raise SystemExit('MAP exceeds device '+field)
                bind(work)


def verdict():
    # quartus_sta itself can return zero even when timing fails.
    folder = TARGET.parent/'fit'
    inputs = folder/'inputs'
    sources = [f for f in TARGET.rglob('*') if f.is_file()]
    assert all((inputs/f.relative_to(TARGET)).read_bytes()==f.read_bytes() for f in sources)
    fit = (folder/'board.fit.summary').read_text()
    assert 'Fitter Status : Successful' in fit and 'Lite Edition' in fit
    usage = (folder/'board.fit.rpt').read_text(errors='replace')
    sta = (folder/'board.sta.summary').read_text()
    rows = re.findall(r"Type  : ([^\n]+)\nSlack : ([-.\d]+)\nTNS   : ([-.\d]+)",sta)
    assert len(rows)==57
    def number(report,field):
        return int(re.search(re.escape(field)+r'\s*[:;]\s*([\d,]+)',report)[1].replace(',',''))
    failed = [dict(check=n,slack_ns=float(s),tns_ns=float(t)) for n,s,t in rows if float(s)<0 or float(t)]
    result = dict(shipping=False, inputs=len(sources), LE=number(fit,'Total logic elements'),
        LAB=number(usage,'Total LABs:  partially or completely used'), M9K=number(usage,'; M9Ks'),
        STA_checks=len(rows), min_slack_ns=min(float(s) for _,s,_ in rows), failed=failed)
    (TARGET.parent/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
    return not failed


if __name__=='__main__':
    if sys.argv[1:]==['--measure']:
        measure()
        sys.exit(0 if verdict() else 1)
    elif sys.argv[1:]==['--report']:
        sys.exit(0 if verdict() else 1)
    elif not sys.argv[1:]:
        prepare(TARGET)
    else:
        raise SystemExit('no argument to prepare, --measure to build once, --report to read prior results')
