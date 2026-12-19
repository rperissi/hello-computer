"""Screen artwork. Coordinates are on the 320 x 200 composition, not camera pixels."""
from math import sin, cos, pi
import numpy as np
from PIL import Image, ImageDraw

# Neutral SHR grays. The drawing code uses 1 for ink and 13 for paper.
PALETTE = [0x000,0x000,0x111,0x222,0x444,0x333,0x555,0x777,
           0x888,0xfff,0xccc,0xddd,0xeee,0xfff,0xaaa,0xbbb]

# The movie does not resolve every character. All interpretive copy is here.
DESKTOP = ['Formulae','Inventory','Editor','Maintenance',
           'Products','Procedures','Lab\nReport','Synthesis',
           'Compounds','Molecular\nDesign','Chemical\nSimulation']
CALC = [
    ['Plexicorp  16.5  MOLECULAR COMPUTATION','SELECT  AL  O  N  MATRIX',
     'BRANCH  05.06','3,4,5,6','C_4H_6O_2'],
    ['Furano [4,3,-b] pyrrole','GLCYL','C_7H_5NO','756  BN  GOJ',
     '2 ring system','5,6','C_4 N C_5 O'],
    ['CYCBF','Cyclopropa [4,5] cyclopenta','[1,2:2,3] cyclopropa [1,2-g]',
     'benzofuran','C_1_3 H_6 O','T C3 B3 R6L5 1B M BX MDJ',
     '3 ring system','3,3,5,5,6','C_3 C_3 C_4 O C_5 C_6']]
DATA = [
    ['ATM  5.0','MIX  2.2','LEN  0.1','EXT  2.9','TTL  0.2'],
    ['CIM 5.0','MAX 2.2','TRM 0.1','EXT 2.9','SHR 0.4','TTL 0.2','MOD  .3','UZO 0.0'],
    ['INSRT -O-O-B','PRJCT -N-O-N','TRNST -O-O-X','VLNCE -O-I-O','RFTNR -N-X-U'],
    ['ACTV 13','MTRX 22','ATOM 14','TRNS 65','AREA 71','MASS 76'],
    ['DENS  2.7','TEMP  750','BOND  1.8','FRAC  0.1','GRID  6.3','STEP  011','PASS  003']]

# Five columns per glyph, bit 0 is the top. Short labels use the same strokes.
FONT = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
    ('7e1111117e 7f49494936 3e41414122 7f4141221c 7f49494941 7f09090901 '
     '3e4141497a 7f0808087f 00417f4100 2040413f01 7f08142241 7f40404040 '
     '7f020c027f 7f0408107f 3e4141413e 7f09090906 3e4151215e 7f09192946 '
     '4649494931 01017f0101 3f4040403f 1f2040201f 3f4038403f 6314081463 '
     '0304780403 6151494543 3e5149453e 00427f4000 4261514946 2141454b31 '
     '1814127f10 2745454539 3c4a494930 0171090503 3649494936 064949291e').split()))
FONT.update(dict(zip('abcdefghijklmnopqrstuvwxyz',
    ('2054545478 7f48444438 3844444420 384444487f 3854545418 087e090102 '
     '0c5252523e 7f08040478 00447d4000 2040443d00 7f10284400 00417f4000 '
     '7c04180478 7c08040478 3844444438 7c14141408 081414187c 7c08040408 '
     '4854545420 043f444020 3c4040207c 1c2040201c 3c4030403c 4428102844 '
     '0c5050503c 4464544c44').split())))
FONT.update({' ':'0000000000','.':'0060600000',',':'0040300000','-':'0808080808',
             '[':'007f414100',']':'0041417f00',':':'0036360000'})
GLYPHS={k:np.array([[(byte>>y)&1 for byte in bytes.fromhex(v)] for y in range(7)],np.uint8)
        for k,v in FONT.items()}
# Nibbles are rows. Preserve the crossbars and diagonals at five scanlines.
SMALL=dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
    ("699f9 e9e9e 78887 e999e f8e8f f8e88 78b97 99f99 e444e 31196 "
     "9aca9 8888f 9ff99 9db99 69996 e9e88 699b7 e9ea9 7861e e4444 "
     "99996 99962 99ff9 99699 aa444 f124f 69996 4c44e e16cf e161e "
     "99f11 f8e1e 68e96 f1244 69696 69716").split()))
SMALL.update({'.':'00004','-':'00e00',' ':'00000'})

class Art:
    def __init__(self, gs):
        self.gs=gs
        self.w,self.h=(320,200) if gs else (560,192)
        self.sx,self.sy=self.w/320,self.h/200
        self.ink,self.paper,self.trim,self.rail=(1,13,10,4) if gs else (0,1,1,0)
        self.cache={}
        self.bases={}

    def point(self,x,y):
        return round(x*self.sx),round(y*self.sy)

    def rect(self,x,y,r,b,c=None,stroke=None):
        self.d.rectangle([self.point(x,y),self.point(r,b)],fill=c,outline=stroke)

    def line(self,*pts,c=None,width=1):
        self.d.line([self.point(*p) for p in pts],self.ink if c is None else c,width)

    def text(self,x,y,string,kind='body',center=False,c=None):
        # Keep the body type small enough to leave the right half of the pane open.
        w,h,advance={'menu':(6,8,8),'title':(5,7,6),'body':(5,7,6),
                     'micro':(4,5,5),'atom':(4,5,5),'result':(9,7,11),
                     'icon':(5,7,6)}[kind]
        if not self.gs:
            w,h,advance={'menu':(10,8,14),'title':(8,7,10),'body':(7,7,10),
                         'micro':(6,5,8),'atom':(6,5,8),'result':(15,7,18),
                         'icon':(8,7,10)}[kind]
        u,v=self.point(x,y)
        if center:u-=((len(string.replace('_',''))-1)*advance+w)//2
        sub=False
        for char in string:
            if char=='_':
                sub=True
                continue
            g=GLYPHS[char]
            hh=5 if sub else h
            if hh==5:
                g=np.array([[(int(row,16)>>shift)&1 for shift in range(3,-1,-1)]
                            for row in SMALL[char.upper()]],np.uint8)
            glyph=Image.fromarray(g*255).resize((w,hh),Image.Resampling.NEAREST)
            self.im.paste(self.ink if c is None else c,(u,v+int(sub)*3,u+w,v+int(sub)*3+hh),glyph)
            if kind=='result' and not self.gs:
                self.im.paste(self.ink,(u+1,v,u+w+1,v+hh),glyph)
            u+=advance
            sub=False

    def menu(self):
        self.rect(13,10,306,24,self.paper,self.ink)
        # The tiny glyph including the notch and leaf in the left end of the strip.
        for j,row in enumerate(('    ## ','   ##  ',' ## ## ','###### ','#####  ','###### ','#######',' ## ## ')):
            for i,z in enumerate(row):
                if z=='#': self.line((34+i,13+j),(34+i+.45,13+j))
        for x,s in [(64,'SHOW'),(106,'MOVE'),(144,'ADD'),(181,'EDIT'),(231,'DELETE'),(282,'NEXT')]:
            self.text(x,13,s,'menu',True)

    def desktop(self,selected):
        for i,label in enumerate(DESKTOP):
            y=[42,87,133][i//4]
            x=[52,119,185,252,52,119,185,252,52,149,239][i]
            on=selected and i==10
            face=self.ink if on else self.paper
            if i<4 or i==6:
                p=[(-10,0),(4,0),(10,5),(10,23),(-10,23),(-10,0)]
                self.d.polygon([self.point(x+a,y+b) for a,b in p],face,self.ink)
                self.line((x+4,y),(x+4,y+5),(x+10,y+5))
            else:
                self.rect(x-13,y+3,x-4,y+8,face,self.ink)
                self.rect(x-15,y+6,x+15,y+22,face,self.ink)
            for j,s in enumerate(label.splitlines()):
                r=len(s)*3+1
                self.rect(x-r,y+26+9*j,x+r,y+35+9*j,self.ink if on else (9 if self.gs else 1))
                self.text(x,y+27+9*j,s,'icon',True,self.paper if on else self.ink)

    def window(self,design):
        x,y,r,b=(40,26,306,188) if design else (13,44,279,178)
        p,k,t=self.paper,self.ink,self.trim
        self.rect(x,y,r,b,p,k)
        self.rect(x+1,y+1,r-1,y+11,t)
        for yy in range(y+2,y+11,2):
            self.line((x+1,yy),(r-1,yy),c=5 if self.gs else 0)
        self.rect(x+10,y+2,x+19,y+10,p,k)
        self.rect(x+76,y+1,x+190,y+11,p)
        self.text(x+133,y+3,'MOLECULAR DESIGN' if design else 'CHEMICAL SIMULATION','title',True)
        self.line((x,y+12),(r,y+12))
        self.rect(r-17,y+12,r,b,self.rail,k)
        self.rect(x,b-12,r,b,self.rail,k)
        for a,d,dx,dy in [(r-17,y+12,0,-1),(r-17,b-24,0,1),
                          (x,b-12,-1,0),(r-34,b-12,1,0)]:
            self.rect(a,d,a+17,d+12,t,k)
            self.d.polygon([self.point(a+8+dx*z+dy*w,d+6+dy*z+dx*w)
                            for z,w in [(4,0),(-3,-4),(-3,4)]],k)
        self.rect(r-17,b-12,r,b,t,k)
        self.line((r-15,b-2),(r-9,b-10),(r-2,b-2),(r-15,b-2))
        self.line((r-9,b-10),(r-9,b-2))
        self.rect(r-17,y+64,r,y+76,p,k)
        thumb=x+(18 if design else 98)
        self.rect(thumb,b-12,thumb+16,b,p,k)

    def base(self,name):
        if name not in self.bases:
            grid=(np.indices((self.h,self.w)).sum(0)%2).astype(np.uint8)
            # A lower-contrast checker keeps the 320-mode desktop from
            # overpowering the black-and-white folder names.
            self.im=Image.fromarray(6+grid*9 if self.gs else grid)
            self.d=ImageDraw.Draw(self.im)
            self.menu()
            if name in ('desk','select','open'):
                self.desktop(name!='desk')
                if name=='open':self.window(False)
            else:
                self.window(name=='chem')
                self.window(name=='design')
            self.bases[name]=self.im
        self.im=self.bases[name].copy()
        self.d=ImageDraw.Draw(self.im)

    def parameters(self,block,stage):
        counts=[[1,4,5],[1,3,5,7],[1,2,3,5,6,8,9]][block]
        for j,s in enumerate(CALC[block][:counts[stage]]):
            if j==counts[stage]-1 and (block,stage) in [(1,0),(1,2),(2,0),(2,1)]:
                s=s[:max(3,len(s)-4)]
            self.text(30,69+j*10,s)

    def ring(self,which,stage):
        # Vertex positions traced from the six successive bond additions. Adjacent
        # polygons reuse the same vertices so the joints join on both pixel grids.
        chains=[
          [[(54,120),(65,114),(78,121),(74,137),(57,138)],
           [(78,121),(90,112),(101,119),(96,134),(74,137)],
           [(101,119),(113,112),(125,118),(124,131),(110,139),(96,134)],
           [(113,112),(113,98),(135,99),(135,113),(125,118)],
           [(135,99),(148,91),(160,99),(160,113),(135,113)],
           [(160,99),(160,84),(173,77),(186,84),(186,99),(173,105)]],
          [[(65,131),(53,124),(53,111),(65,103)],
           [(65,103),(79,110),(79,124),(65,131)],
           [(79,110),(94,104),(107,111),(107,124),(94,131),(79,124)],
           [(107,111),(123,104),(134,111),(134,125),(107,124)],
           [(134,111),(134,97),(148,90),(161,97),(161,111),(148,118)],
           [(161,97),(175,90),(189,97),(189,111),(175,118),(161,111)]],
          [[(84,87),(97,94),(97,107),(84,114)],
           [(97,94),(110,87),(123,94),(123,107),(110,114),(97,107)],
           [(97,107),(110,114),(110,127),(97,134),(84,127),(84,114)],
           [(110,127),(123,134),(136,127),(136,114),(123,107)],
           [(136,114),(149,107),(162,114),(162,127),(149,134),(136,127)],
           [(123,94),(136,87),(149,94),(149,107),(136,114),(123,107)]]]
        for j,pts in enumerate(chains[which][:stage+1]):
            self.line(*(pts+([] if len(pts)==4 else pts[:1])))
            if j%2==1:
                (x,y),(u,v)=pts[1:3]
                self.line((x+1,y+2),(u-2,v+2))
            x,y=pts[1]
            self.text(x,y-10,['O','23','N','13b','O','11a'][j],'micro',True)
        if stage==5:
            for x,y,s in [(59,143,'5a'),(87,143,'14'),(110,142,'O'),(135,137,'12a'),(175,124,'10a')]:
                self.text(x,y,s,'micro',True)

    def sphere(self,x,y,r,tilt=0):
        # Circles use monitor units (the horizontal scale is 5/6 vertically).
        def ellipse(a,b,ang):
            u,v=cos(ang),sin(ang)
            return [(x+1.2*(u*a*cos(q)-v*b*sin(q)),y+v*a*cos(q)+u*b*sin(q))
                    for q in np.linspace(0,2*pi,39)]
        self.line(*ellipse(r,r,0))
        for f in (.27,.62,.87):
            self.line(*ellipse(r,r*f,tilt),c=6 if self.gs else 0)
        self.line(*ellipse(.30*r,r,tilt),c=5 if self.gs else 0)

    def detail(self,j,blink=False):
        if j==0:
            self.sphere(166,80,9,.65)
            if blink:return
            self.rect(149,66,191,95,stroke=self.ink)
            self.line((149,82),(137,82),(106,126))
            x,y=51,116
        else:
            self.sphere(102,101,16,-.1)
            self.sphere(173,76,8,.4)
            self.line((173,76),(186,70),(211,82))
            if j==1:
                self.line((117,111),(151,142),(227,142))
                self.line((227,92),(227,157))
                x,y=232,94
            elif j==2:
                self.line((102,101),(107,91),(96,78))
                self.d.ellipse([self.point(69,73),self.point(135,129)],outline=self.ink)
                self.line((135,101),(187,101),(187,145))
                x,y=192,105
            else:
                self.sphere(206,83,14,.9)
                self.line((102,101),(109,91),(97,78))
                if j==3:
                    self.line((184,64),(223,64),(223,102),(184,102))
                    self.line((223,82),(267,82),(267,112),(225,136))
                    x,y=161,111
                else:
                    self.line((172,76),(160,63),(110,63),(157,121),(184,121))
                    x,y=189,114
        for row,s in enumerate(DATA[j]):
            self.text(x,y+8*row,s,'micro')

    def molecule(self,pose,stage=6,labels=False):
        # Traced sphere centers at five poses, in the rectified 384 x 288 reference.
        keys=[0,5,10,15,21]
        paths=[
          [(133,84),(137,89),(99,105),(91,120),(87,135)],
          [(139,116),(136,127),(121,138),(119,151),(118,157)],
          [(148,105),(147,110),(112,120),(109,130),(107,136)],
          [(163,143),(166,147),(161,150),(165,151),(164,157)],
          [(193,119),(187,122),(172,119),(164,114),(163,117)],
          [(203,146),(204,146),(208,147),(201,139),(199,137)],
          [(231,127),(233,125),(221,112),(207,103),(203,97)],
          [(251,149),(253,145),(253,133),(239,122),(235,114)],
          [(210,192),(213,190),(222,182),(229,180),(233,174)],
          [(227,210),(231,207),(257,198),(262,192),(265,183)]]
        centers=[]
        for path in paths:
            x,y=[np.interp(pose,keys,seq) for seq in zip(*path)]
            centers.append((round(x*.824-2),round(y*.685)))
        n=[0,2,4,5,7,8,10][stage]
        radii=[7,16,9,7,12,16,9,12,7,17]
        for i in range(n):
            x,y=centers[i]
            self.sphere(x,y,radii[i],pose*.052+i*.54)
        for a,b in [(0,2),(1,2),(2,3),(1,3),(3,4),(4,6),(3,5),(5,6),(6,7),(4,7),(5,8),(8,9)]:
            if max(a,b)<n:self.line(centers[a],centers[b],width=2)
        if labels:
            # Fixed offsets keep the letters on their own centers when
            # atoms cross. Knock out only the wires directly behind text.
            boxes=[]
            for i,dx,dy,s in [(0,-6,-14,'H'),(2,22,-14,'H'),(4,-11,-20,'AC'),
                              (5,-10,-35,'H'),(6,4,-15,'H'),(7,28,-8,'AC'),
                              (1,13,20,'AL'),(3,10,11,'H'),(8,-12,3,'H'),
                              (5,29,12,'AL'),(9,24,-18,'AL')]:
                x,y=centers[i]
                tx,ty=x+dx,y+dy
                w=3*len(s)
                assert 42+w<=tx<=285-w and 40<=ty<=134
                assert all(abs(tx-u)>w+r or abs(ty-v)>8 for u,v,r in boxes)
                boxes.append((tx,ty,w))
                self.rect(tx-w,ty-1,tx+w,ty+6,self.paper)
                self.text(tx,ty,s,'atom',True)
            self.rect(44,140,170,165,self.paper,self.ink)
            self.text(107,144,'TRANSPARENT','result',True)
            self.text(107,155,'ALUMINUM','result',True)

    def spinning(self,pose):
        self.base('design')
        self.molecule(pose,labels=True)
        return np.asarray(self.im).copy()

    def draw(self,k):
        if k in self.cache:return self.cache[k]
        if k in (180,199): self.base('desk' if k==180 else 'select')
        elif k<=228:
            self.base('open')
            if k>=226:self.parameters(0,k-226)
        elif 469<=k<=474 or 529<=k<=534 or 362<=k<=367:
            self.base('chem')
            j=0 if k>=469 and k<529 else 1 if k>=529 else 2
            self.ring(j,k-[469,529,362][j])
        elif 481<=k<=484 or 517<=k<=523:
            self.base('chem')
            if k<500:self.parameters(1,k-481)
            else:self.parameters(2,k-517)
        elif k<700:
            self.base('design')
            self.detail({256:0,262:0,497:1,508:2,540:3,380:4}[k],k==262)
        else:
            self.base('design')
            if k<793:self.molecule(0,k-780)
            else:self.molecule(0 if k==793 else min(21,(k-791)//2),labels=k==849)
        self.cache[k]=np.asarray(self.im).copy()
        return self.cache[k]

    def preview(self,k):
        a=self.draw(k)
        pal=np.array([[((p>>n)&15)*17 for n in (8,4,0)] for p in PALETTE],np.uint8)
        im=Image.fromarray(pal[a] if self.gs else a*255)
        return im.resize((1280,4800) if self.gs else (1120,2688),Image.Resampling.NEAREST).resize(
            (1280,960) if self.gs else (1120,840),Image.Resampling.BOX)
