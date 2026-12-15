# SPDX-License-Identifier: MIT
"""Relink matched complete ARM images from the original object order and header tool."""
import argparse
from contextlib import ExitStack
import json
import re
import subprocess
from pathlib import Path
from nes_input_oracle1192 import compiler
from nes_delta231 import sha
from stage_nes_borrow1192 import SRC,stage

def run(out, receiver_stage=None, *, window_stage=None, optimize=(), rebuild=(), runtime_flags=(),receiver_flags=(),staged_units=(),sd_stage=None):
    # The MinGW LTO plugin cannot open the tool DLL through a Korean path.
    with ExitStack() as stack:
        def mapped(path):
            free=next(c+':' for c in 'WVUTS' if not Path(c+':/').exists())
            subprocess.run(['subst',free,path],check=True)
            stack.callback(subprocess.run,['subst',free,'/d'],check=True)
            return Path(free+'/')
        cc=compiler()
        root=SRC.parents[4]
        work=mapped(root)
        arm=mapped(cc.parent.parent)
        out=work/out.resolve().relative_to(root)
        source=work/SRC.relative_to(root)
        return link(out,source,arm/'bin'/cc.name,receiver_stage,window_stage=window_stage,optimize=optimize,rebuild=rebuild,runtime_flags=runtime_flags,receiver_flags=receiver_flags,sd_stage=sd_stage,staged_units=staged_units)

def link(out,source,cc,receiver_stage=None, *, window_stage=None, optimize=(), rebuild=(), runtime_flags=(),receiver_flags=(),staged_units=(),sd_stage=None):
    out.mkdir(parents=True,exist_ok=True)
    obj=source/'obj-nes-100'
    objs=re.findall(r'^LOAD (obj-nes-100/[^\n]+?\.o)\s*$',(obj/'sd2snes.map').read_text(),re.M)
    assert len(objs)==79 and len(set(objs))==len(objs)
    flags=['-fstack-usage','-gdwarf-2','-DF_OSC=8000000UL','-I.','-Iinclude','-Iinclude/arm',
           '-Os','-mthumb','-mcpu=cortex-m4','-mfloat-abi=hard','-nostartfiles',
           '-Wall','-Wstrict-prototypes','-Werror','-Wno-strict-aliasing','-Iobj-nes-100','-Istm32f4xx',
           '-std=gnu99','-ffunction-sections','-fdata-sections','-DGBC_DIAGNOSTIC',
           '-DGBC_PROBE_G12','-DGBC_SAVE_G12','-DGBC_DUMP_G12','-DGBC_RGB774']
    result={}
    for name in ('control','candidate'):
        d=out/name;d.mkdir(exist_ok=True)
        src=d/'nes_native_runtime165.c'
        if name=='candidate' or receiver_stage:stage(source,src)
        else:src.write_bytes((source/src.name).read_bytes())
        new=d/'nes_native_runtime165.o'
        listing=d/'image.map';image=d/'image.elf';payload=d/'image.bin';header=d/'fw.hdr'
        link_objs=[str(new) if n=='obj-nes-100/nes_native_runtime165.o' else n for n in objs]
        additional = []
        if receiver_stage and name=='candidate':
            receiver = d/'nes_native165.c'
            receiver_stage(source, receiver)
            target = receiver.with_suffix('.o')
            link_objs[link_objs.index('obj-nes-100/nes_native165.o')] = str(target)
            additional.append([cc,*flags,*receiver_flags,'-c',receiver,'-o',target])
        if sd_stage and name=='candidate':
            sd=d/'sdnative.c'
            sd_stage(source,sd)
            target=sd.with_suffix('.o')
            link_objs[link_objs.index('obj-nes-100/stm32f4xx/sdnative.o')]=str(target)
            additional.append([cc,*flags,'-c',sd,'-o',target])
        roots=[]
        if window_stage and name=='candidate':
            window=d/'nes_sink_window184.c'
            roots=window_stage(source,window)
            target=window.with_suffix('.o')
            link_objs[link_objs.index('obj-nes-100/nes_sink_window184.o')]=str(target)
            additional.append([cc,*flags,*optimize,'-c',window,'-o',target])
        if optimize and name=='candidate':
            for unit in rebuild:
                target=d/(unit+'.o')
                link_objs[link_objs.index('obj-nes-100/'+unit+'.o')]=str(target)
                unit_root=d if unit in staged_units else source
                additional.append([cc,*flags,*optimize,'-c',unit_root/(unit+'.c'),'-o',target])
            roots.extend(optimize)
        commands=[*additional,[cc,*flags,*(runtime_flags if name=='candidate' else ()),'-c',src,'-o',new],
                  [cc,*flags,*link_objs,*roots,'-Tstm32f401.ld','-Wl,-u,nes_menu_state_io,-u,nes_menu_state_resume',
                   '-Wl,--gc-sections,-u,nes_rom_verify,-u,nes_rom_verified_start','-Wl,-Map='+str(listing),'-o',image],
                  [cc.with_name('arm-none-eabi-objcopy.exe'),'--gap-fill','0xff','-O','binary','-R','.fwhdr',image,payload],
                  [source/'utils/genhdr.exe','-s','STM3','-h','0x200','-o',header,payload]]
        with (d/'build.log').open('wb') as log:
            for c in commands:
                p=subprocess.run(c,cwd=source,stdout=log,stderr=subprocess.STDOUT)
                if p.returncode:raise RuntimeError(str(d/'build.log'))
        if window_stage and payload.stat().st_size+header.stat().st_size>212992:
            raise ValueError('ARM flash overflow including .data and header')
        firmware=d/'firmware.stm'
        firmware.write_bytes(header.read_bytes()+payload.read_bytes())
        result[name]=dict(bytes=firmware.stat().st_size,free=212992-firmware.stat().st_size,sha=sha(firmware))
    result['original']=dict(bytes=(obj/'firmware.stm').stat().st_size,sha=sha(obj/'firmware.stm'))
    out.joinpath('link.json').write_text(json.dumps(result,indent=2))
    print(result)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path)
    run(p.parse_args().out)
