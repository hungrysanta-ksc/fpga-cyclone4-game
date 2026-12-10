"""Independently count full 33-cell rows, using only PPU pins at the two split screens."""
from play_cart1143 import OUT
def count(key):
    cells=[[] for _ in range(224)]
    for record in (OUT/(key+'-pins.txt')).read_bytes().splitlines():
        _,s,y,x,c=record.split()
        v=int(s,16)
        if not ((v>>297)&1):continue
        x=(v>>308)&511
        y=(v>>317)&511
        pos=int(x>=329) if x>=321 else ((x+7)>>3)+1
        y=y+(x>=321)-8
        if 0<=y<224 and pos<=32:
            assert len(cells[y])==pos,(pos,y,x,len(cells[y]))
            cells[y].append((v>>241&16383,v>>291&3,v>>237&7))
    assert all(len(row)==33 for row in cells)
    prior=last=None
    before=after=0
    saved=[]
    for i,row in enumerate(cells):
        identity=[v[:2] for v in row]
        fine=row[0][2]
        changed=identity!=prior
        split=changed or fine!=last+1
        before+=split
        after+=changed
        if split and not changed:saved.append(i+8)
        prior,last=identity,fine
    return dict(original=before,exact=after,shared_lines=saved)
if __name__=='__main__':
    for k in ['f1800','f2100']:print(count(k))
