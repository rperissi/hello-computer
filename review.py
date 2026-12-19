"""Export one HC_RECORD=1 MAME test directory at monitor proportions."""
from pathlib import Path
import argparse
import re
import subprocess
from PIL import Image
from build import WORK, TITLE, DISK, script, spin

def screen(im,gs):
    if gs:
        assert im.size==(704,231)
        im=im.crop((32,16,672,216))
    else:
        assert im.size==(560,192)
    w=2*im.width
    return im.convert('RGB').resize((w,im.height*(24 if gs else 35)),Image.Resampling.NEAREST).resize(
        (w,w*3//4),Image.Resampling.BOX)

def export(run,out):
    gs=run.name.startswith('hc-apple2gs')
    shr=(run/DISK).stat().st_size==800*1024
    build=WORK/('IIgs' if shr else 'IIe')
    disk=(build/DISK).read_bytes()
    assert disk==(run/DISK).read_bytes()
    log=(run/'test.log').read_text()
    assert 'COMPLETE' in log
    keyboard=re.search(r'KEYBOARD\s+([0-9.]+)',log)
    start=(keyboard or re.search(r'DEMO\s+([0-9.]+)',log))[1]
    ticks=len(list(run.glob('movie-????.png'))) if keyboard else sum(n for k,n in script()+spin())
    assert ticks>0
    assert all((run/f'movie-{i:04d}.png').is_file() for i in range(ticks))
    if shr:
        out=out/'SHR'
    out.mkdir(parents=True,exist_ok=True)
    prefix=out/TITLE
    with Image.open(run/('title.png' if keyboard else 'result.png')) as raw:
        result=screen(raw,gs)
    result.save(run/'result-4x3.png')
    print(prefix,result.size,result.width/result.height,flush=True)
    # Convert in RGB before chroma subsampling. Each column stays whole.
    scale=('crop=640:200:32:16,scale=1280:4800:flags=neighbor,scale=1280:960:flags=area'
           if gs else 'scale=1120:6720:flags=neighbor,scale=1120:840:flags=area')
    subprocess.run(['ffmpeg','-n','-loglevel','error','-framerate','60','-i',run/'movie-%04d.png',
                    '-ss',start,'-t',str(ticks/60),'-i',run/'sound.wav',
                    # Channel zero is the emulated speaker. The IIgs starts
                    # at a lower volume, so bring it up for the video only.
                    '-af','pan=mono|c0=c0,volume='+('10' if gs else '1'),
                    '-c:a','aac','-b:a','128k',
                    '-vf','format=rgb24,'+scale+',format=rgb24,setsar=1','-frames:v',str(ticks),
                    '-c:v','libx264','-crf','13','-preset','veryfast','-pix_fmt','yuv420p',
                    '-movflags','+faststart',str(prefix)+'.mp4'],check=True)
    with open(str(prefix)+'.po','xb') as f:
        f.write(disk)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    export(args.run,args.out)
