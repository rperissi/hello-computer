"""Boot one finished disk in a clean MAME profile. Compare all cues to the compiler."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import wave
import numpy as np
from PIL import Image
from build import HERE,WORK,DISK,script,spin,BEATS,HOLD,info_page

machine=sys.argv[1]
gs=machine.startswith('apple2gs') and not os.getenv('HC_DHGR')
build=WORK/('IIgs' if gs else 'IIe')
seq=script()+spin()
title=len(script())-1
out=Path(tempfile.mkdtemp(prefix='hc-'+machine+'-',dir='/tmp'))
print(out,flush=True)
image=shutil.copy2(build/DISK,out)
assert Path(image).stat().st_size==(800 if gs else 140)*1024
cmd=[os.environ.get('MAME','mame'),machine,'-rompath',os.environ.get('MAME_ROMS',str(HERE/'roms')),
     '-noreadconfig','-nothrottle','-skip_gameinfo','-sound','none','-video','none',
     '-cfg_directory',out,'-nvram_directory',out,'-snapshot_directory',out,
     '-autoboot_script',HERE/'test.lua','-seconds_to_run','125','-wavwrite',out/'sound.wav',
     '-flop3' if gs else '-flop1',image]
with (out/'test.log').open('w') as log:
    subprocess.run(cmd,cwd=out,env=dict(os.environ,HC_SHR=str(int(gs)),HC_OUT=str(out),
                   HC_IIGS=str(int(machine.startswith('apple2gs'))),
                   HC_TITLE=str(title),HC_TICKS=str(sum(n for k,n in seq))),
                   stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
report=(out/'test.log').read_text()
assert 'COMPLETE' in report,report[:500]
selector='\n'.join(line for line in report.splitlines() if line.startswith('EXIT'))
assert '/HELLO.COMPUTER/' in selector and 'HELLO.SYSTEM' in selector and 'RETURN: Select' in selector,selector
if machine.startswith('apple2gs'):
    assert 'NONBLACK' not in report
    assert re.findall(r'BORDER\s+(\d+)',report)==['0','6']
    for name in ('idle','help','desktop','result','turn','quit'):
        with Image.open(out/(name+'.png')) as im:
            rgb_im=im.convert('RGB')
            border=rgb_im.getpixel((0,0))
            assert (border==(0,0,0))==(name!='quit'),(name,border)
            for x in (0,im.width-24):
                assert rgb_im.crop((x,0,x+24,im.height)).getcolors()==[(24*im.height,border)],name
with Image.open(out/'boot.png') as loading:
    assert loading.convert('RGB').getbbox() is None,'Unexpected screen during frame loading'
with Image.open(out/'idle.png') as desktop:
    assert desktop.convert('RGB').getbbox() is not None,'Desktop stayed blank'
def rgb(name):
    with Image.open(out/(name+'.png')) as im:
        return im.convert('RGB').tobytes()
assert rgb('beforeHelp')==rgb('idle')!=rgb('help')
assert rgb('help')==rgb('info')==rgb('reopened')
assert rgb('resumed')==rgb('selected')
text=(out/'help.bin').read_bytes()
for addr,line in info_page(gs):
    assert text[addr-0x400:addr-0x400+40]==line,addr
observed=[(int(i),int(t)) for i,t in re.findall(r'CUE\s+(\d+)\s+(\d+)',report)]
assert [i for i,t in observed]==list(range(len(seq))),observed[:10]
def compare(i,k,prefix=''):
    actual=(out/f'{prefix}{i}.bin').read_bytes()
    expected=(build/f'{prefix}{k}.raw').read_bytes()
    if not gs:
        # Only the first 120 bytes in each 128-byte group are visible.
        # The player leaves the eight screen holes as it found them.
        def visible(data):
            return b''.join(data[j:j+120] for j in range(0,len(data),128))
        actual,expected=visible(actual),visible(expected)
    assert actual==expected,(i,k,len(actual),sum(x!=y for x,y in zip(actual,expected)))
t=0
for (i,done),(k,delay) in zip(observed,seq):
    compare(i,k)
    if i:assert done>observed[i-1][1],(i,k,done)
    t+=delay
loop=int(re.search(r'LOOP\s+(\d+)',report)[1])
assert abs(loop-t)<=2,loop
for label,cue,mode in [('idle',0,1),('desktop',0,0),('manual',0,1),('selected',1,1),
                       ('help',0,1),('info',1,0),('resumed',1,0),
                       ('title',title,1),('paused',title,1),('reset',0,1)]:
    assert re.search(rf'SHOT\s+{label}\s+{cue}\s+{mode}\b',report),label
turns=[(int(i),int(t)) for i,t in re.findall(r'SPIN\s+(\d+)\s+(\d+)',report)]
cycle=spin()
assert len(turns)>=4*len(cycle),len(turns)
assert abs(turns[0][1]-HOLD)<=6,turns[0]
assert abs(observed[title+1][1]-observed[title][1]-HOLD)<=6
for j,(i,done) in enumerate(turns):
    assert i==title+1+j%len(cycle)
    if j:assert done>turns[j-1][1]
    compare(j,cycle[j%len(cycle)][0],'spin-')
guards=[tuple(map(int,m)) for m in re.findall(r'GUARD\s+(\d+)\s+(\d+)\s+(\d+)',report)]
print('Keyboard poses',len(turns),'guard readings',guards)
assert len(guards)==2 and 0<guards[0][1]<25 and guards[1][1]==0 and all(g[2]>title for g in guards)
tones=[float(v) for v in re.findall(r'TONE\s+([0-9.]+)',report)]
print('Speaker onsets', [round(v,3) for v in tones[:13]])
assert len(tones)==26,tones
target=[18.44]+[v/60 for v in BEATS]+[25.60]
assert max(abs(a-b) for a,b in zip(tones,target))<.085,tones[:13]
poses=[(int(i),float(v)) for i,v in re.findall(r'POSE\s+(\d+)\s+([0-9.]+)',report)]
assert [i for i,v in poses]==list(range(title-11,title+1))*2,poses
for j in (0,1):
    onsets=tones[j*13+1:j*13+12]
    offsets=[v-a for (_,v),a in zip(poses[j*12:j*12+11],onsets)]
    print('Chirp to finished pose (ms)',[round(v*1000) for v in offsets])
    assert all(.02<v<.14 for v in offsets)
    assert all(abs((v-onsets[0])-(b-BEATS[0])/60)<.02 for v,b in zip(onsets,BEATS))
start=float(re.search(r'DEMO\s+([0-9.]+)',report)[1])
with wave.open(str(out/'sound.wav')) as w:
    rate=w.getframerate()
    pitches=[]
    for onset,expected in zip(tones,([932]+[4770]*11+[2410])*2):
        w.setpos(round((start+onset+.002)*rate))
        signal=np.frombuffer(w.readframes(rate//50),'<i2')[::w.getnchannels()]
        pitch=int(np.argmax(abs(np.fft.rfft(signal,rate))))
        assert abs(pitch-expected)<expected*.015,(onset,pitch,expected)
        pitches.append(pitch)
print('Measured Hz',pitches[:13])
print(machine,len(seq),'pixel buffers match, loop',loop,'refreshes, keys OK')
