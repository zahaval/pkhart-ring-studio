"""Ring photos from the complete bare bands (Artlist, December 2026: five gold bands, 1 to 5 wraps, no stones, 16:9).
Each is put in the studio's 900px frame at the size and place of the photo it replaces (ring 705px wide from x=100,
the loose bottom wire passing through the same point, SEAT), so the bottom stone hangs where it did.
On four of the five the loose bottom wire runs on to the left, past where the stone hangs on the real ring. There it is
ended at the same place as before: the piece beyond is taken off (floor filled in from the floor around it) and the
wire's own rounded end is moved to the new end. Nothing else is changed. Rose and silver are the gold photo recoloured.
usage: build_from_new_bands.py SRC_DIR OUT_DIR   (reads SRC_DIR/gold-N.png, writes OUT_DIR/<metal>/ring-N.jpg)"""
import os, sys, numpy as np
from PIL import Image
from scipy import ndimage
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import spsolve
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/'
src=open(R+'tools/make_ring_photos.py').read(); ns={'__file__':R+'tools/make_ring_photos.py'}; exec(src[:src.index('def erase_curved')],ns); tint=ns['tint']
SRC,OUT=sys.argv[1],sys.argv[2]
SEAT={1:(589,509),2:(572,602),3:(567,574),4:(566,619),5:(560,670)}     # where the bottom stone's right end sits, on the wire
END={1:544,2:529,3:522,5:517}                                           # where the loose wire ends (4 already ends there)
TH={1:62,2:77,3:56,5:54}                                                # the loose wire's thickness at its end, in the frame
THEND={2:83}                                                            # its thickness where it is ended, if not the same
def gold(a):
    mx=a.max(-1); mn=a.min(-1); return ((mx-mn)/np.maximum(mx,1)>0.25)&(a[...,0]-a[...,2]>45)
def lowest(g,x): ys=np.nonzero(g[:880,x])[0]; return ys.max()
def frame(n):
    im=Image.open(f'{SRC}/gold-{n}.png').convert('RGB'); a=np.asarray(im).astype(float); g=gold(a)
    xs=np.nonzero(g.any(0))[0]; L,Rr=xs.min(),xs.max(); s=705.0/(Rr-L); sx,sy=SEAT[n]
    big=im.resize((int(round(im.width*s)),int(round(im.height*s))),Image.LANCZOS); c=Image.new('RGB',(900,900),(255,255,255)); c.paste(big,(int(round(100-L*s)),0))
    return c
def shorten(a,n):
    g=gold(a); sx,sy=SEAT[n]; th=TH[n]; xe=END[n]; H,W=a.shape[:2]
    bot={x:lowest(g,x) for x in range(150,sx+60)}; x=sx+40
    while bot[x-1]>=bot[x]-8: x-=1
    tip=x; xs=np.arange(tip+th,sx+60); k=np.polyfit(xs,[bot[v] for v in xs],2); B=lambda v: np.polyval(k,v)      # the wire's lower edge, as a line
    while g[int(B(tip-1)-0.7*th):int(B(tip-1)-0.3*th),tip-1].any(): tip-=1                                # its very end: the last column with gold along its middle
    print('  ring',n,'wire ends at',tip,'-> ended at',xe)
    yy,xx=np.mgrid[:H,:W].astype(float)
    def capsule(x0,t=None):              # the wire with a round end at x0: how far inside it each pixel is (>0 inside)
        r=(t or th)/2.0; c=B(np.maximum(xx,x0+r))-r; d=np.where(xx>=x0+r, r-np.abs(yy-c), r-np.hypot(xx-(x0+r),yy-c)); return d
    old=capsule(tip-1)
    if os.environ.get('BANDS_DEBUG'):
        dbg=a.copy(); line=(np.abs(old)<0.6); dbg[line]=(255,0,0); x0=max(0,tip-40); y0=int(B(tip))-int(th*2.2)
        Image.fromarray(dbg[y0:y0+int(th*3.4),x0:x0+420].astype(np.uint8)).resize((1260,int(th*3.4)*3),Image.LANCZOS).save(os.environ['BANDS_DEBUG']+f'/dbg-{n}.png')
    mx=a.max(-1); mn=a.min(-1); sat=(mx-mn)/np.maximum(mx,1); plain=(mn>200)&(sat<0.10)
    below=yy>B(np.maximum(xx,tip+th/2.0))-th/2.0                                                               # under the wire's centre line: only floor there
    hole=(old>-np.where(below,4.0,np.where(xx<xe-4,2.5,0.5)))&(xx<xe+0.5*th)
    the=THEND.get(n,th); hole|=(capsule(tip-1,the)>-0.5)&(xx>=xe-4)&(xx<xe+0.5*th)
    solid=ndimage.binary_opening(g&~hole,structure=np.ones((5,5),bool))                                        # the gold that stays, without hairlines left along the piece's edge
    near=np.where(xx<xe-4,16,10)
    hole|=(old>-near)&(xx>tip-14)&(xx<xe+0.5*th)&~plain&~ndimage.binary_dilation(solid,iterations=1)   # those hairlines, and the shadow that lay between the piece and the band above
    Bc=B(np.maximum(xx,tip+th/2.0)); hole|=(yy>Bc-th/2.0)&(yy<Bc+20)&(xx>tip-8)&(xx<xe-2)       # and the contact shadow under the piece taken off
    floor=plain&~ndimage.binary_dilation(g,iterations=4)
    known=~hole&floor                                                  # the floor is filled in from plain floor only, never from the gold beside it
    ys,xs_=np.nonzero(hole); idx=-np.ones((H,W),int); idx[ys,xs_]=np.arange(len(ys)); N=len(ys); rows=[];cols=[];vals=[]; diag=np.full(N,1e-5); rhs=np.full((N,3),1e-5*252.0)
    for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
        y2=np.clip(ys+dy,0,H-1); x2=np.clip(xs_+dx,0,W-1); nb=idx[y2,x2]; isu=nb>=0; kn=known[y2,x2]&~isu; p=np.arange(N)
        rows+=list(p[isu]); cols+=list(nb[isu]); vals+=[-1.0]*int(isu.sum()); np.add.at(diag,p[isu],1.0); np.add.at(diag,p[kn],1.0); np.add.at(rhs,p[kn],a[y2[kn],x2[kn]])
    A=csr_matrix((vals+list(diag),(rows+list(range(N)),cols+list(range(N)))),shape=(N,N)); sol=np.stack([spsolve(A,rhs[:,c]) for c in range(3)],-1)
    out=a.copy(); out[ys,xs_]=sol
    kept=g&~hole; rim=(hole&ndimage.binary_dilation(kept,iterations=1))|(kept&ndimage.binary_dilation(hole,iterations=1)); bl=np.stack([ndimage.gaussian_filter(out[...,c],0.8) for c in range(3)],-1); out=np.where(rim[...,None],bl,out)   # the band above keeps a soft edge where the piece lay against it
    # the floor in and around the filled piece is featureless: it is smoothed there (gold left out of the average), so no edge of the piece shows
    mx2=out.max(-1); mn2=out.min(-1); F=((mn2>170)&((mx2-mn2)/np.maximum(mx2,1)<0.16)&~ndimage.binary_dilation(g&~hole,iterations=2))|hole; Ff=F.astype(float)
    for sg,grow,fe in ((10,26,9),(4,10,4)):
        wsum=np.maximum(ndimage.gaussian_filter(Ff,sg),1e-3); sm=np.stack([ndimage.gaussian_filter(out[...,c]*Ff,sg) for c in range(3)],-1)/wsum[...,None]
        w=(ndimage.gaussian_filter(ndimage.binary_dilation(hole,iterations=grow).astype(float),fe)*Ff)[...,None]; out=out*(1-w)+sm*w
    # the wire's own end, moved to the new end: the same pixels, each column slid along the wire to its new place, fading into the wire on the right
    D=xe-tip; P=int(1.7*th); r=th/2.0; xr=tip+r; sl=(B(xr+1)-B(xr)); yv=np.arange(H,dtype=float); moved=out.copy()
    for x in range(tip-4,tip+P):
        dy=B(x+D)-(B(x) if x>=xr else B(xr)+sl*(x-xr))                                                         # this column's wire is that much lower at its new place
        bd=B(x+D)
        for c in range(3): moved[:,x+D,c]=np.interp(bd-dy-(bd-yv)*th/the,yv,a[:,x,c])                             # and as thick as the wire is there
    al=np.clip(capsule(xe-1,the)+0.5,0,1); t=np.clip((xx-(xe+0.75*th))/(P-0.75*th-2),0,1); al=al*(1-t*t*(3-2*t))*(xx<xe+P-1)
    return out*(1-al[...,None])+moved*al[...,None]
def place(a,n):
    """slide the frame up or down so the loose wire's centre at the seat is on SEAT's height"""
    g=gold(a); sx,sy=SEAT[n]; th=TH.get(n); b=lowest(g,sx)
    if th is None:
        t=b
        while g[t-1,sx] or g[t-2,sx] or g[t-3,sx]: t-=1
        th=b-t+1
    return sy-(b-th/2.0)
for n in range(1,6):
    c=frame(n); a=np.asarray(c).astype(float); dy=int(round(place(a,n)))
    c2=Image.new('RGB',(900,900),(255,255,255)); c2.paste(c,(0,dy)); a=np.asarray(c2).astype(float)
    if n in END: a=shorten(a,n)
    H,W=a.shape[:2]; yy,xx=np.mgrid[:H,:W]; e=np.clip(np.minimum(np.minimum(xx,W-1-xx),np.minimum(yy,H-1-yy))/40.0,0,1)
    a=255-(255-a)*np.where(gold(a),1.0,e)[...,None]                       # the frame's outer edge fades to the page's white
    for metal in ('gold','rose','silver'):
        os.makedirs(f'{OUT}/{metal}',exist_ok=True); px=a if metal=='gold' else tint(a,metal,None)
        Image.fromarray(np.clip(px,0,255).astype(np.uint8)).save(f'{OUT}/{metal}/ring-{n}.jpg',quality=93)
