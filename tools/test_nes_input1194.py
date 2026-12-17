# SPDX-License-Identifier: MIT
"""Check actual linked receivers including provisional declarations and fail-closed recovery."""
import argparse
import hashlib
import json
import struct
from collections import defaultdict
from pathlib import Path

from nes_delta231 import BASE, sha
from nes_input_oracle1194 import EarlyOracle
from run_nes_input_arm1192 import Receiver, RECEIVER
from elftools.elf.elffile import ELFFile
from elftools.dwarf.dwarf_expr import DWARFExprParser

BUFFER = 0x20016000


def read_blocks(path):
    frames = defaultdict(list)
    for line in path.read_text().splitlines():
        gen, index, data = line.split()
        assert int(index)==len(frames[int(gen)])
        frames[int(gen)].append(bytes.fromhex(data))
    return frames


def fixture(frames):
    """Deliberately distinct wire segmentation for standalone parser tests only."""
    out = {}
    for gen, blocks in frames.items():
        first = blocks[0]
        assert first[:2]==b"\xe0\0" and first[12:14]==b"\xff\xff"
        cut=next(i for i in range(1,len(blocks)) if blocks[i][:2]!=b"\xff\xff")
        begin=first[:4]+bytes.fromhex('2237000000000000')
        declare=b"\xe0\x05"+first[2:12]
        out[gen]=[begin+first[12:],*blocks[1:cut],declare,*blocks[cut:]]
    return out


def record(index, value, generation=1):
    return struct.pack(">HHQ",0xe000+index,generation,value)


def layout(path):
    with path.open('rb') as f:
        d=ELFFile(f).get_dwarf_info()
        for cu in d.iter_CUs():
            for die in cu.iter_DIEs():
                attrs=die.attributes
                if (die.tag!='DW_TAG_structure_type' or getattr(attrs.get('DW_AT_name'),'value',None)!=b'nes_native165'
                    or 'DW_AT_byte_size' not in attrs):
                    continue
                def member(ch):
                    attr=ch.attributes['DW_AT_data_member_location']
                    if isinstance(attr.value,int):
                        return attr.value
                    ops=DWARFExprParser(d.structs).parse_expr(attr.value)
                    assert len(ops)==1 and ops[0].op_name=='DW_OP_plus_uconst'
                    return ops[0].args[0]
                return attrs['DW_AT_byte_size'].value, {
                    ch.attributes['DW_AT_name'].value.decode():member(ch)
                    for ch in die.iter_children() if ch.tag=='DW_TAG_member' and 'DW_AT_name' in ch.attributes}
    raise ValueError("receiver not found in ELF")


def packet(cpu,tok,data):
    assert 0<len(data)<=256
    cpu.uc.mem_write(BUFFER,data)
    return bool(cpu.call('nes_native165_packet',[RECEIVER,tok,BUFFER,len(data)]))


def declaration(groups):
    return record(5,(0x2234<<48)|(groups<<42)|(1<<36)|(224<<28))


def literal(start, values):
    assert 0<len(values)<=4
    return struct.pack('>HH',0x1000+start,1)+bytes(2*(4-len(values)))+struct.pack('>'+len(values)*'H',*values)


def negative_and_literal(elf, positions, full_frame):
    cpu=Receiver(elf)
    begin=record(0,0x2237<<48)
    abort=record(2,6)
    def reset():
        cpu.call('nes_native165_reset',[RECEIVER])
    def run(parts, expect):
        reset()
        results=[packet(cpu,(65530+i)&65535,p) for i,p in enumerate(parts)]
        assert results==expect,(results,expect)
    results={}
    zero=declaration(1)
    for groups in range(1,5):
        n=33*groups
        values=list(range(0x3120,0x3120+n))
        literals=[literal(at,values[at:at+4]) for at in range(0,n,4)]
        seq=[begin,*literals,declaration(groups)]
        run(seq,[True]*len(seq))
        restored=cpu.uc.mem_read(RECEIVER+positions['maps'],n*2)
        assert restored==struct.pack('<'+n*'H',*values)
        assert int.from_bytes(cpu.uc.mem_read(RECEIVER+positions['at'],2),'little')==n
        assert int.from_bytes(cpu.uc.mem_read(RECEIVER+positions['records'],2),'little')==n
        results['literal_tail_'+str((n-1)%4+1)]=n
        if n==33:
            bad=bytearray(literals[-1]);bad[4]=1
            run([begin,*literals[:-1],bytes(bad),zero],[True]*(len(literals)+1)+[False])
            run([begin,*literals,declaration(2)],[True]*(len(literals)+1)+[False])
            run([begin,*literals,zero,zero],[True]*(len(literals)+2)+[False])
            wrong=bytearray(zero);wrong[3]=2
            run([begin,*literals,bytes(wrong)],[True]*(len(literals)+1)+[False])
    original=full_frame[0]
    assert original[12:14]==b'\xff\xff' and original[14:16]==b'\0\x01'
    damaged=bytearray(original[12:])
    damaged[8]^=1  # stored inner CRC, independently of outer wire CRC
    for name,parts in {
        'inner_map_CRC':[begin,bytes(damaged)],
        'bad_begin_flags':[record(0,(0x2237<<48)|1)],
        'declaration_before_begin':[zero],
        'missing_map':[begin,zero],
        'metadata_before_declaration':[begin,record(4,0)],
        'end_before_declaration':[begin,record(1,0)],
        'commit_before_declaration':[begin,record(3,0)],
        'wrong_abort_generation':[begin,record(2,6,2)],
        'raw_address_gap':[begin,literal(4,[1,2,3,4])],
    }.items():
        run(parts,[True]*(len(parts)-1)+[False])
        results[name]='rejected'
    # The transport monotonically consumes tokens including a canceled frame.
    run([begin,literal(0,[1,2,3,4]),abort,begin,literal(0,[5,6,7,8])],[True]*5)
    results.update(abort_then_new_input=True, wrong_sealed_generation='rejected',
                   duplicated_declaration='rejected',nonzero_tail_padding='rejected',wrong_count='rejected')
    # An explicit ABORT permits legacy re-entry even after provisional writes.
    # Cross token wrap using the linked SPI polls and the original full frame.
    run([begin,literal(0,[1,2,3,4]),abort],[True,True,True])
    cpu.token=(65530+3)&65535
    cpu.measure(905,full_frame)
    results['abort_to_legacy_checked_D2'] = len(full_frame)
    return results


def spi_guards(captures, queued, linked, wrapper_path):
    oracle=EarlyOracle(wrapper_path,queued,build=False,production=linked,capture_profile=captures)
    g=975
    # Directed scheduling cases select the phase of the old display. The
    # blocks, source production times, handshake gaps and executable are fixed.
    request=dict(gen=g,start=1000,ack=370000,capture=310000,borrow=True)
    valid=oracle.request(request)
    assert valid['first_input']<request['capture']
    assert valid['end_d2']<oracle.d3<valid['commit_d2']
    assert valid['early_blocks'] and valid['effective_ack']<=valid['e0']<=valid['ea']<=valid['rearm']<=oracle.d3
    original_stream=[(op,idx,length) for op,_,_,idx,length in oracle.trace]
    faults={}
    for fault in ('crc','token','stop','identity','rearm_crc'):
        reply=oracle.request(dict(request,fault=fault))
        assert reply['commit'] is None and reply['commit_d2'] is None and 'D3' not in reply['counts']
        if fault in ('identity','stop'):
            assert not reply['ea']
        faults[fault]={'popped_blocks':oracle.index,'checked_old_EA':bool(reply['ea'])}
    again=oracle.request(request)
    assert again['commit_d2'] and [(op,idx,length) for op,_,_,idx,length in oracle.trace]==original_stream
    retail_ids={}
    for board_id in (0x7c,0x8b):
        acquired=EarlyOracle(wrapper_path,queued,build=False,production=linked,capture_profile=captures)
        acquired.uc.mem_write(acquired.symbols['nes_board_id'],bytes([board_id]))
        ret=acquired.request(request)
        assert ret['counts']['D2']==valid['counts']['D2'] and ret['commit_d2']
        assert ret['ea']<=ret['rearm']<=acquired.d3<=ret['commit_d2']
        retail_ids[hex(board_id)]=dict(first_D1_delta_clocks=ret['first_input']-valid['first_input'],
                                      COMMIT_D2_delta_clocks=ret['commit_d2']-valid['commit_d2'])
    return dict(generation=g,phase='directed old fence',bytes_source=sha(captures.parent/'d1.hex'),
                narrow_board_id_sensitivity=retail_ids,
                capture_ready=sha(captures),backlogged_ready=sha(queued),
                signed_first_ready=valid['first_ready']-request['capture'],
                signed_first_D1=valid['first_input']-request['capture'],
                valid_D2=valid['counts']['D2'],valid_early_D2=valid['early_blocks'],reject=faults,
                clean_restart=again['commit_d2'])


def report(out, capture=None, queued=None, offers=None):
    proto=BASE/'probes/nes-input1194'
    prior=BASE/'probes/nes-input1192/link01/candidate/image.elf'
    candidate=proto/'link02/candidate/image.elf'
    blocks=BASE/'probes/nes-board1193/series03/d1.hex'
    source=read_blocks(blocks)
    data=read_blocks(capture) if capture else fixture(source)
    assert set(source)==set(data)
    cpus=[Receiver(f) for f in (prior,candidate)]
    for cpu in cpus: cpu.call('nes_native165_reset',[RECEIVER])
    size,positions=layout(candidate)
    assert (size,positions)==layout(prior)
    digest=hashlib.sha256()
    all_counts=[]
    for g in sorted(source):
        images=[]
        for cpu,inputs in zip(cpus,(source[g],data[g])):
            cpu.measure(g,inputs)
            state=bytearray(cpu.uc.mem_read(RECEIVER,size))
            # Token and cached D0 reflect differing packet counts on the wire.
            # Compare the rest including every map, raster, tile, OBJ, CRC
            # coverage count, receiver state and scratch byte after consume.
            for field,length in [('next_token',2),('status183',8)]:
                at=positions[field];state[at:at+length]=bytes(length)
            images.append(state)
        assert images[0]==images[1],(g,[(i,a,b) for i,(a,b) in enumerate(zip(*images)) if a!=b][:12])
        digest.update(images[1]);all_counts.append([len(source[g]),len(data[g])])
    proto_report=negative_and_literal(candidate,positions,source[905])
    old=(BASE/'probes/nes-input1192/link01/candidate/firmware.stm').read_bytes()
    current_ctl=(proto/'link02/control/firmware.stm').read_bytes()
    assert old[512:]==current_ctl[512:]
    result=dict(scope='Linked Cortex-M4 receiver and guard routines under Unicorn; SPI bytes and ready bounds from the selected RTL where supplied; transfer callbacks model the peripheral. No physical ARM timing.',
                protocol='2237 reserves a generation for checked map blocks. E005 supplies the actual 2234 counts; every populated map word and every later coverage count must agree before D3.',
                link=json.loads((proto/'link02/link.json').read_text()),
                control_payload_identical_1192=True,original_1192_elf=sha(prior),
                candidate_1194_elf=sha(candidate),candidate_wrapper=sha(proto/'linked-arm02/borrow.elf'),
                source=sha(blocks),candidate_wire=sha(capture) if capture else 'locally resegmented parser fixture',
                frames=len(source),compared_receiver_bytes=size-10,
                receiver_readback_sha256=digest.hexdigest(),wire_counts=[sum(c) for c in zip(*all_counts)],
                exclusions='Only next_token (2 bytes) and cached D0/status183 (8 bytes) differ with wire segmentation.',
                boundaries=proto_report)
    if offers or queued:
        assert offers and queued and capture and capture.resolve()==(offers.parent/'d1.hex').resolve()
        result['spi_paths']=spi_guards(offers,queued,candidate,proto/'linked-arm02')
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(result['frames'],result['wire_counts'],result['receiver_readback_sha256'],len(proto_report))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('--d1',type=Path)
    p.add_argument('--late',type=Path,help='measured backlogged queue block times')
    p.add_argument('--offers',type=Path,help='per-block signed raw-clock readiness vs capture close')
    a=p.parse_args()
    report(a.out,a.d1,a.late,a.offers)
