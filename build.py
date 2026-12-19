"""Compile the double hi-res and SHR shows to sparse byte spans."""
from pathlib import Path
import argparse, os, struct, subprocess
import numpy as np
from art import Art, PALETTE

HERE=Path(__file__).resolve().parent
TITLE='Hello Computer'
DISK=TITLE+'.po'
VERSION='1.0'
WORK=Path(os.getenv('AL_BUILD',HERE/'build')).resolve()

# Measured high-note attacks quantized once to the 60 Hz display clock.
BEATS=(1431,1441,1451,1461,1471,1481,1492,1503,1513,1523,1533)
POSES=(794,*range(797,834,4))
HOLD=3*60

def script():
    # Measured at 60 Hz from first desktop. IDs refer to frames of the MOV.
    at=[(0,180),(62,199),(105,218),(127,226),(130,227),(133,228)]
    def steps(t,k,n,odd=0):
        at.extend((t+(5*i+odd)//2,k+i) for i in range(n))
    def blink(t):
        at.extend((t+dt,k) for dt,k in [(0,256),(20,262),(25,256),(45,262)])
    def second(t,odd):
        steps(t,517,7,odd)
        steps(t+30,529,6,odd)
    def block(t,odd):
        steps(t,469,6,odd)
        steps(t+30,481,4,odd)
        at.extend([(t+60,497),(t+90,508)])
        second(t+120,odd)
    blink(183)
    block(233,0)
    at.append((413,540))
    steps(453,362,6)
    at.append((483,380))
    # Cutaway 1 spans ticks 518..719.
    second(540,1)
    at.append((600,540))
    blink(640)
    steps(690,481,4,1)
    block(720,1)
    at.append((898,540))
    # Cutaway 2 spans ticks 900..1433. Use six assembly steps before the turn.
    steps(938,362,6)
    at.append((968,380))
    steps(1020,481,4,1)
    steps(1050,469,6,1)
    at.extend([(1080,497),(1110,508)])
    second(1140,1)
    at.append((1200,540))
    steps(1240,362,6)
    at.extend([(1270,380),(1310,497),(1340,508),(1370,540)])
    at.extend((1400+5*j,781+j) for j in range(5))
    at.append((1425,793))
    assert len(BEATS)==len(POSES)
    at.extend(zip(BEATS,POSES))
    at.append((1536,849))
    return [(k,b-a) for (a,k),(b,_) in zip(at,at[1:]+[(1536+HOLD,0)])]

def spin():
    # Trace the original arc, reusing each labeled pose on the way back.
    # Both endpoints occur only once. The title pause is not part of the cycle.
    arc=[20,19,18,16,14,12,11,10,9,8]
    return [(1800+i,8) for i in arc+arc[-2::-1]+[21]]

def dhgr_row(y,aux):
    return (y&7)*1024+((y>>3)&7)*128+(y>>6)*40+8192*aux

def pack(a,gs):
    if gs:return ((a[:,::2]<<4)|a[:,1::2]).tobytes()
    bits=a.reshape(192,40,2,7)
    buf=np.zeros(16384,np.uint8)
    for y,row in enumerate(np.packbits(bits,axis=3,bitorder='little').reshape(192,40,2)):
        i=dhgr_row(y,0)
        buf[i:i+40]=row[:,1]
        buf[i+8192:i+8232]=row[:,0]
    return buf.tobytes()

def spans(old,new,gs):
    # Encode DHGR in display order. Bits 7..14 are y, bit 6 selects
    # the auxiliary half of the line and bits 0..5 are the byte within it.
    if not gs:
        def linear(buf):
            return b''.join(buf[i:i+40] for y in range(192) for i in
                            (dhgr_row(y,0),dhgr_row(y,1)))
        old,new=linear(old),linear(new)
    data=bytearray()
    prev=-256
    i=0
    while i<len(new):
        if old[i]==new[i]:
            i+=1
            continue
        limit=min(len(new),i+120)
        if not gs:limit=min(limit,i+40-i%40)
        j=i+1
        while j<limit and new[j]==new[i]:j+=1
        fill=j-i>=5
        if not fill:
            j=i+1
            while j<limit:
                if new[j:j+3]==old[j:j+3] or new[j:j+5]==new[j:j+1]*5:break
                j+=1
            while j>i+1 and new[j-1]==old[j-1]:j-=1
        addr=0x2000+i if gs else (i//40)*64+i%40
        white=0xdd if gs else 0x7f
        op=j-i if not fill else (128+j-i if new[i]==white else 127)
        if not gs and not fill:
            # DHGR pixels use seven bits. Mark the last literal byte with
            # bit 7 so the opcode itself can hold the destination delta.
            if 0<addr-prev<126:data.append(addr-prev)
            else:data.extend(struct.pack('<BH',126,addr))
            data.extend(new[i:j])
            data[-1]|=128
        else:
            data.append(op)
            if 0<addr-prev<256:data.append(addr-prev)
            else:data.extend(struct.pack('<BH',0,addr))
            if not fill:data.extend(new[i:j])
            elif op==127:data.extend((j-i,new[i]))
        prev=addr
        i=j
    data.append(0)
    return bytes(data)

def patches(gs):
    art=Art(gs)
    frames={}
    changes={}
    seq=[]
    sources={}
    last=None
    for k,duration in script():
        # During the blink only the outline changes. Avoid redrawing
        # the whole window on the 1 MHz machines just to restore it.
        if not gs and k==256 and last==262:
            k=1256
            frames[k]=frames[256]
        if k not in frames:frames[k]=pack(art.draw(k),gs)
        seq.append((k,duration))
        sources.setdefault(k,set()).add(last)
        last=k
    for k,_ in spin():
        if k not in frames:frames[k]=pack(art.spinning(k-1800),gs)
        sources.setdefault(k,set()).add(last)
        last=k
    assert frames[last]==frames[849]
    # Cover the union of pixels that might need restoring for each cue.
    for k,prev in sources.items():
        dst=frames[k]
        if None in prev:
            old=bytes(b^255 for b in dst)
        else:
            a=np.frombuffer(dst,np.uint8)
            diff=np.any([np.frombuffer(frames[p],np.uint8)!=a for p in prev],axis=0)
            old=(a^diff).tobytes()
        changes[k]=spans(old,dst,gs)
    return changes,seq,frames

def verify(changes,seq,frames,gs):
    buf=bytearray(len(frames[180]))
    for k,_ in (seq+spin())*2+seq+spin()*2:
        p=changes[k]
        i=dst=0
        while p[i]:
            n=p[i]
            i+=1
            compact=not gs and n<127
            if compact:
                step=0 if n==126 else n
            else:
                step=p[i]
                i+=1
            if step:dst+=step
            else:
                dst=int.from_bytes(p[i:i+2],'little')
                i+=2
            if compact:
                start=i
                while p[i]<128:i+=1
                out=p[start:i]+bytes([p[i]&127])
                i+=1
            elif n==127:
                out=p[i+1:i+2]*p[i]
                i+=2
            elif n&128:out=bytes([0xdd if gs else 0x7f])*(n&127)
            else:
                out=p[i:i+n]
                i+=n
            offset=dst-0x2000 if gs else dhgr_row(dst>>7,(dst>>6)&1)+(dst&63)
            buf[offset:offset+len(out)]=out
        assert buf==frames[k],k

def scheduled(seq,gs):
    # Most incremental steps finish within one refresh. Give a window change
    # time to paint BEFORE the first letter or bond is due, otherwise the first
    # few additions all complete on one refresh. Costs in stock MAME VBLs.
    lead=dict(zip([218,256,262,469,481,497,508,517,529,540,362,380,781],
                  [6,7,2,5,5,5,2,5,2,4,5,4,2] if gs else
                  [12,13,2,8,9,9,3,8,3,9,8,9,4]))
    if not gs:
        lead[1256]=2
        lead[508]=5
    # No drawing lead on the stepped turn. The chirp starts each update.
    end=target=sum(n for k,n in seq)
    durations=[]
    for k,delay in reversed(seq):
        target-=delay
        cost=lead.get(k,0)
        begin=min(target,end-1)-cost
        # The title uses all eight delay bits. It never waits for a key.
        assert 0<end-begin<(256 if k==849 else 128)
        durations.append(end-begin)
        end=begin
    assert end==0
    return durations[::-1]

def info_page(gs):
    # Two preformatted 40-column lines fit at the end of each cue array.
    # Apple text page 1 is interleaved in three groups of eight rows.
    lines=[
        (2, f'HELLO.COMPUTER   VERSION {VERSION}'),
        (4, 'APPLE IIGS   /   320 X 200' if gs else 'APPLE II   /   MONO 560 X 192'),
        (7, 'By Rob Perissi 2026'),
        (8, 'a2cogs.com'),
        (12,'Type anything to enter the formula.'),
        (13,'Or should I just punch up clear?'),
        (16,'Open-Apple-D     Demo on/off'.ljust(30)),
        (17,'Open-Apple-H/I   Help and info'),
        (18,'Open-Apple-Q     Quit'.ljust(30)),
        (21,'Press any key to return'),
    ]
    for row,text in lines:
        assert len(text)<=40
        address=0x400+(row%8)*128+(row//8)*40
        # Inverse, uppercase title strip. Other lines use normal text.
        line=bytes((c&63 if row==2 else c|128) for c in text.center(40).encode('ascii'))
        yield address,line

def compile_show(gs,path):
    changes,seq,frames=patches(gs)
    verify(changes,seq,frames,gs)
    # Low byte / high byte / memory selector / wait, four parallel arrays.
    # On the IIe selectors 0 and 1 are regular RAM. Regions 3 and 7 use
    # the two auxiliary language card banks, 5 is low auxiliary memory.
    # Leave the main language card intact for ProDOS QUIT.
    layout=([(2,0,0xc000),(3,0,0xc000),(4,0,0xc000)] if gs else
            [(7,0xd000,0x1000),
             (3,0xd000,0x3000),(5,0x0e00,0x1200),(1,0x4000,0x8000),
             (0,0x4400,0x7b00)])
    chips={bank:bytearray() for bank,_,_ in layout}
    where={}
    for k,patch in sorted(changes.items(),key=lambda a:-len(a[1])):
        for bank,base,limit in sorted(layout,key=lambda r:r[2]-len(chips[r[0]])):
            if len(chips[bank])+len(patch)<=limit:
                where[k]=(base+len(chips[bank]),1 if bank==5 else bank)
                chips[bank].extend(patch)
                break
        else:raise ValueError(f'out of RAM at {k}, {sum(map(len,changes.values()))} bytes')
    index=bytearray(1024)
    waits=scheduled(seq,gs)+[n for k,n in spin()]
    assert len(waits)<=256-80, 'Cue arrays overlap the info page'
    for i,(k,n) in enumerate(seq+spin()):
        address,bank=where[k]
        index[i]=address&255
        index[256+i]=address>>8
        index[512+i]=bank
        # Stop on a complete diagram in keyboard mode. Play through the turn.
        index[768+i]=waits[i] | (128 if n>=14 and (k<781 or k==1256) else 0)
    copies=[]
    # The first eight rows fit in the cue arrays. Keep additional rows
    # after the player's code, outside the frame index.
    extra=bytearray()
    for i,(dest,line) in enumerate(info_page(gs)):
        if i<8:
            offset=(i//2)*256+176+(i%2)*40
            index[offset:offset+40]=line
            source=f'${0x4000+offset:04x}'
        else:
            source=f'info_extra+{len(extra)}'
            extra.extend(line)
        copies.append(f'        lda {source},x\n        sta ${dest:04x},x\n')
    (path/'info-extra.bin').write_bytes(extra)
    (path/'info.inc').write_text(''.join(copies))
    print(path.name,len(seq),'cues;',sum(map(len,changes.values())),'bytes;',
          'free by region:',[limit-len(chips[b]) for b,_,limit in layout])
    data=bytearray()
    for bank,base,limit in layout:
        if not gs and bank==0:data.extend(index)
        data.extend(chips[bank].ljust(limit,b'\0'))
    if gs:data.extend(index)
    (path/'frames').write_bytes(data)
    keys=[k for k,n in seq]
    # Align the single beep at 1:51.7 with the nearest circled sphere.
    ticks=np.cumsum([0]+[n for k,n in seq])
    beep=min((i for i,k in enumerate(keys) if k==508),key=lambda i:abs(ticks[i]-1106))
    marks=dict(COUNT=len(seq),LIMIT=len(waits),GS=int(gs),BEEP=beep,
               TURN=keys.index(781),CHIRP=keys.index(POSES[0]))
    (path/'params.inc').write_text(''.join(f'{k} = {v}\n' for k,v in marks.items()))
    (path/'palette.bin').write_bytes(struct.pack('<16H',*PALETTE))
    for k,v in frames.items():(path/f'{k}.raw').write_bytes(v)
    for k,_ in spin():
        (path/f'spin-{k}.raw').write_bytes(frames[k])
    (path/'order.txt').write_text(''.join(f'{k} {n}\n' for k,n in seq+spin()))

def disk(gs,system):
    p=WORK/('IIgs' if gs else 'IIe')
    p.mkdir(exist_ok=True,parents=True)
    compile_show(gs,p)
    def run(*cmd,**kw):
        subprocess.run(cmd,cwd=p,check=True,**kw)
    for name,base in [('player','0800'),('boot','2000')]:
        run('ca65','-I',p,'--bin-include-dir',p,HERE/(name+'.s'),'-o',name+'.o')
        run('ld65','-t','none','-S','0x'+base,'-Ln',name+'.lbl','-o',name,name+'.o')
    if system is None:
        return
    ac,blocks,prodos=system
    image=p/DISK
    temp=p/'new.po'
    temp.unlink(missing_ok=True)
    run(ac,'-pro800' if gs else '-pro140',temp,'HELLO.COMPUTER')
    with temp.open('r+b') as f:f.write(blocks)
    for data,name,kind,addr in [(prodos,'PRODOS','SYS','2000'),
                                 ((p/'boot').read_bytes(),'HELLO.SYSTEM','SYS','2000'),
                                 ((p/'player').read_bytes(),'HELLO.COMPUTER','BIN','0800'),
                                 ((p/'frames').read_bytes(),'FRAMES','BIN','4000')]:
        run(ac,'-p',temp,name,kind,'0x'+addr,input=data)
    run(ac,'-l',temp)
    temp.replace(image)

def boot_files(donor):
    # Only the boot blocks and the operating system come from the donor.
    # Never use a build output as an input, even through a symlink.
    for folder in ('IIe','IIgs'):
        for name in (DISK,'new.po'):
            if donor.resolve()==(WORK/folder/name).resolve():
                raise SystemExit('Keep the donor disk outside the build directory.')
    with donor.open('rb') as f:blocks=f.read(1024)
    if len(blocks)!=1024 or blocks[0]!=1:
        raise SystemExit('Expected a bootable ProDOS-order .po image.')
    ac=os.environ.get('AC','ac')
    prodos=subprocess.check_output([ac,'-g',donor,'PRODOS'])
    if not prodos:
        raise SystemExit('The donor must contain PRODOS at its root.')
    return ac,blocks,prodos

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--disk',type=Path,metavar='DONOR.po',
                        help='also create boot disks using a ProDOS 8 system disk')
    args=parser.parse_args()
    system=boot_files(args.disk) if args.disk else None
    disk(False,system)
    disk(True,system)
