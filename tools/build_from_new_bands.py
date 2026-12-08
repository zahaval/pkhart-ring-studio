"""Ring photos from the complete bare bands (Artlist, December 2026: five gold bands, 1 to 5 wraps, no stones, 16:9).
Each is put in the studio's 900px frame at the size and place of the photo it replaces (ring 705px wide from x=100).
The band itself is not edited in any way: the picture is only scaled and placed, and the frame's outer edge fades to
the page's white. Rose and silver are the gold photo recoloured.
Prints, per ring, where the loose bottom wire ends and the seat for the bottom stone there (for RINGS in index.html).
usage: build_from_new_bands.py SRC_DIR OUT_DIR   (reads SRC_DIR/gold-N.png, writes OUT_DIR/<metal>/ring-N.jpg)"""
import os, sys, numpy as np
from PIL import Image
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/'
src=open(R+'tools/make_ring_photos.py').read(); ns={'__file__':R+'tools/make_ring_photos.py'}; exec(src[:src.index('def erase_curved')],ns); tint=ns['tint']
SRC,OUT=sys.argv[1],sys.argv[2]
LINE={1:(589,509),2:(572,602),3:(567,574),4:(566,619),5:(560,670)}     # a point the loose wire's centre passes through (as on the photo it replaces)
TH={1:62,2:77,3:56,4:42,5:54}                                           # the loose wire's thickness at its end, in the frame
TUCK=45                                                                 # how far the wire's end reaches in under the bottom stone
def gold(a):
    mx=a.max(-1); mn=a.min(-1); return ((mx-mn)/np.maximum(mx,1)>0.25)&(a[...,0]-a[...,2]>45)
def lowest(g,x): ys=np.nonzero(g[:880,x])[0]; return ys.max()
def frame(n):
    im=Image.open(f'{SRC}/gold-{n}.png').convert('RGB'); g=gold(np.asarray(im).astype(float))
    xs=np.nonzero(g.any(0))[0]; L,Rr=xs.min(),xs.max(); s=705.0/(Rr-L)
    big=im.resize((int(round(im.width*s)),int(round(im.height*s))),Image.LANCZOS); c=Image.new('RGB',(900,900),(255,255,255)); c.paste(big,(int(round(100-L*s)),0))
    a=np.asarray(c).astype(float); sx,sy=LINE[n]; dy=int(round(sy-(lowest(gold(a),sx)-TH[n]/2.0)))
    c2=Image.new('RGB',(900,900),(255,255,255)); c2.paste(c,(0,dy)); return np.asarray(c2).astype(float)
def wire_end(a,n):
    g=gold(a); sx,sy=LINE[n]; th=TH[n]; bot={x:lowest(g,x) for x in range(150,sx+60)}; x=sx+40
    while bot[x-1]>=bot[x]-8: x-=1
    tip=x; xs=np.arange(tip+th,sx+60); k=np.polyfit(xs,[bot[v] for v in xs],2); B=lambda v: np.polyval(k,v)
    while g[int(B(tip-1)-0.7*th):int(B(tip-1)-0.3*th),tip-1].any(): tip-=1
    return tip,(tip+TUCK,int(round(B(tip+TUCK)-th/2.0)))
for n in range(1,6):
    a=frame(n); tip,seat=wire_end(a,n); print('ring',n,'wire ends at x',tip,'seat',seat)
    H,W=a.shape[:2]; yy,xx=np.mgrid[:H,:W]; e=np.clip(np.minimum(np.minimum(xx,W-1-xx),np.minimum(yy,H-1-yy))/40.0,0,1)
    a=255-(255-a)*np.where(gold(a),1.0,e)[...,None]
    for metal in ('gold','rose','silver'):
        os.makedirs(f'{OUT}/{metal}',exist_ok=True); px=a if metal=='gold' else tint(a,metal,None)
        Image.fromarray(np.clip(px,0,255).astype(np.uint8)).save(f'{OUT}/{metal}/ring-{n}.jpg',quality=93)
