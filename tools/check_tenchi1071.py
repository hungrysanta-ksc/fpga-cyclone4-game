"""Compare the real title fields at the PPU tap, capture boundary and linked ARM."""
import re
from prepare_compat1071 import OUT
from package_mixed1068 import passed
from check_ff3_backdrop1046 import captured, check

TITLE = re.compile(r"TITLE\s+(\d+) valid=([01]) errors=([0-9a-f]+) patch=([0-9a-f]+) count=\s*(\d+) groups=\s*(\d+) objects=\s*(\d+) colors=([0-9a-f]+) mask=([0-9a-f]+)")


def read_fields(path):
    fields = {}
    for row in path.read_text(errors="replace").splitlines():
        m = TITLE.search(row)
        if m:
            f,valid,errors,patch,count,groups,objects,colors,mask=m.groups()
            fields[int(f)] = dict(valid=int(valid),errors=int(errors,16),patch_errors=int(patch,16),
                                  raw=int(count),groups=int(groups),objects=int(objects),colors=int(colors,16).bit_count(),
                                  mask=int(mask,16))
    return fields


def colors(rgb):
    # Compare geometry independent of the emulators' RGB palette choices.
    ids = {}
    result = bytearray()
    for i in range(8*256*3,232*256*3,3):
        key=rgb[i:i+3]
        result.append(ids.setdefault(key,len(ids)))
    return result


def inspect_plans(expected, pattern=None, *, explicit_alt=False, differences=None, reconstructed=None):
    import struct
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_R2
    if pattern is None:
        pattern=(OUT/"tenchi-title.chr").read_bytes()
        assert len(pattern)==8192
    def attach(frame,m,writer,out,video):
        tiles={}
        def capture(u,pc,size,unused):
            ptr=u.reg_read(UC_ARM_REG_R2)
            _,slot,tag,kind,mask,*rest=struct.unpack("<3H2B16B8H",u.mem_read(ptr,40))
            # New plans use a validity bitmap, so zero can be a real alternate
            # tag or an unused slot. Older links used the 0xffff sentinel.
            valid=u.mem_read(ptr+40,1)[0] if explicit_alt else None
            bitmap=bytearray(64)
            if kind!=2:
                for y in range(8):
                    if not mask & (1<<y):continue
                    alt=rest[16+y]
                    use_alt=bool(valid & (1<<y)) if explicit_alt else alt!=65535
                    lo_tag=alt if use_alt else tag
                    lo=pattern[lo_tag*16+rest[2*y]]
                    hi=pattern[tag*16+8+rest[2*y+1]]
                    for x in range(8):
                        bitmap[y*8+x]=((lo>>(7-x))&1)+2*((hi>>(7-x))&1)
            tiles[kind==1,slot]=bitmap
        m.u.hook_add(UC_HOOK_CODE,capture,None,writer,writer)
        def finish(scroll,geometry):
            _,_,raster,_,_,palette,raw=geometry
            maps=struct.unpack("<2048H",m.u.mem_read(out+video["map"],4096))
            oam=bytes(m.u.mem_read(out+video["oam"],544))
            sprites=m.u.mem_read(out+video["objects"],1)[0]
            screen=bytearray(256*224)
            for y,(h,v) in enumerate(scroll):
                r=raster[y]
                if r>>49&1:
                    slot=(r>>50)&7
                    screen[y*256:(y+1)*256]=bytes(raw[slot*256:(slot+1)*256])
                    continue
                mask=r>>36&255
                sy=(v+y+1)&255
                bg=bytearray(256)
                for x in range(256):
                    sx=(h+x)&511
                    pos=(sx>>8)*1024+(sy>>3)*32+((sx>>3)&31)
                    word=maps[pos]
                    off=(sy&7)*8+(sx&7)
                    pix=tiles[False,word&1023][off] if mask&8 and (x>=8 or mask&2) else 0
                    bg[x]=pix
                    pal=(word>>10)&7
                    screen[y*256+x]=palette[(pal//4)*32+(pal%4)*4+pix] if pix else palette[0]
                if mask&16:
                    # OAM arbitration precedes BG priority. An opaque sprite
                    # behind BG still blocks sprites later in OAM at this X.
                    claimed=bytearray(256)
                    for i in range(sprites):
                        x,top,slot,attr=oam[i*4:i*4+4]
                        dy=(y-top)&255
                        if dy>=8:continue
                        for dx in range(min(8,256-x)):
                            if x+dx<8 and not(mask&4):continue
                            pix=tiles[True,slot][(7-dy if attr&128 else dy)*8+(7-dx if attr&64 else dx)]
                            if not pix or claimed[x+dx]:continue
                            claimed[x+dx]=1
                            if (attr&0x30)==0x30 or not bg[x+dx]:
                                pal=(attr>>1)&7
                                screen[y*256+x+dx]=palette[(pal//4)*32+16+(pal%4)*4+pix]
            if reconstructed is not None:reconstructed[frame]=bytes(screen)
            errors=sum(a!=b for a,b in zip(screen,expected[frame],strict=True))
            if differences is not None:
                differences.extend((i%256,i//256+8) for i,(a,b) in
                                   enumerate(zip(screen,expected[frame],strict=True)) if a!=b)
            return dict(reconstructed_pixels=len(screen),reconstructed_mismatches=errors)
        return finish
    return attach


def verify():
    base=OUT/"tenchi-base/resume-sxrom-vsim.log"
    candidate=OUT/"tenchi-rows/resume-sxrom-vsim.log"
    passed(base,"PASS opening capture trace")
    passed(candidate,"PASS opening capture trace")
    old,new=read_fields(base),read_fields(candidate)
    visible=[f for f,item in new.items() if item["colors"]>=3]
    assert len(visible)>=2 and all(new[f]["valid"] and not new[f]["errors"]
                                   and not new[f]["patch_errors"] for f in visible), (old,new)
    controls={int(f):dict(valid=int(v),errors=int(e,16),patch=int(p,16))
              for f,v,e,p in re.findall(r"^# CONTROL (\d+) ([01]) ([0-9a-f]+) ([0-9a-f]+)",candidate.read_text(errors="replace"),re.M)}
    assert all(f in controls for f in visible)
    assert any(not controls[f]["valid"] and controls[f]["errors"] & 0x800 for f in visible)
    assert any(not controls[f]["valid"] and controls[f]["patch"] & 8 and new[f]["valid"]
               for f in controls if new[f]["mask"]==6)
    mask=0
    splits={}
    for line in (OUT/"tenchi-mask.trace").read_text().splitlines():
        fields=line.split()
        if fields[0]=="MASK":
            mask=int(fields[4],16)
        elif fields[0]=="REG" and fields[4]=="2006" and mask&8:
            frame,y,x=map(int,fields[1:4])
            if 8<=y<232 and 2<=x<=256:
                splits.setdefault(frame,set()).add(y)
    assert splits and max(map(len,splits.values()))<=7
    reference={i:colors((OUT/f"tenchi-reference-{i}.rgb").read_bytes()) for i in range(13,31)}
    native={}
    for line in candidate.read_text(errors="replace").splitlines():
        if not line.startswith("# TITLE_PIXELS "): continue
        _,_,number,data=line.split()
        pixels=bytes.fromhex(data)
        assert len(pixels)==224*256
        native[int(number)]=pixels
    assert visible==sorted(native) and len(set(native.values()))>=2
    # Cold CPU alignment may differ between systems. Choose a single offset
    # for the whole moving sequence and require a one-to-one palette mapping.
    def normalized(pixels):
        seen={}
        return bytes(seen.setdefault(c,len(seen)) for c in pixels)
    sequence={f:normalized(pixels) for f,pixels in native.items()}
    totals=[]
    for offset in range(min(reference)-min(visible),max(reference)-max(visible)+1):
        errors=[sum(a!=b for a,b in zip(sequence[f],reference[f+offset],strict=True)) for f in visible]
        totals.append((sum(errors),offset,errors))
    total,offset,errors=min(totals)
    assert any(e==0 for e in errors)
    pairs={}
    for f,e in zip(visible,errors):
        ref=f+offset
        diff=[i for i,(a,b) in enumerate(zip(sequence[f],reference[ref],strict=True)) if a!=b]
        # The two PPU implementations can apply an in-scanline address write
        # at different dots. All unaffected lines must match the reference.
        rows=sorted({i//256+8 for i in diff})
        assert set(rows)<=splits.get(ref,set()),(f,ref,e,rows)
        pairs[f]=dict(reference=ref,pixel_mismatches=e,pixels=224*256,
                      mismatch_scanlines=rows,mismatch_x=([min(i%256 for i in diff),max(i%256 for i in diff)] if diff else []))
    records=list(captured(candidate))
    assert [f for f,_ in records]==visible
    plans={mode:check(OUT/mode/"link/src",[],records,fold_backdrop=True,board=0x86,inspect_frame=inspect_plans(native)) for mode in ("debug","release")}
    assert all(not frame["reconstructed_mismatches"] for frames in plans.values() for frame in frames.values()),plans
    return dict(before=old,after=new,simultaneous_control=controls,pixels=pairs,plans=plans,
                reference_split_fields=len(splits),maximum_reference_split_rows=max(map(len,splits.values())))
