"""Ring photos from the complete bare bands (Artlist, December 2026: five gold bands, 1 to 5 wraps, no stones, 16:9).
Each is put in the studio's 900px frame at the size and place of the photo it replaces (ring 705px wide from x=100).
The loose bottom wire ends at a different place on each picture; here it is ended at the same place on all five (END,
where the 4-wrap picture's wire ends by itself): only the piece of that wire beyond END is taken off (floor filled in
from the floor around it) and the wire's own rounded end is moved to the new end. No other band is changed.
Rose and silver are the gold photo recoloured. Prints the seat for the bottom stone on each ring (for RINGS in index.html).
usage: build_from_new_bands.py SRC_DIR OUT_DIR   (reads SRC_DIR/gold-N.png, writes OUT_DIR/<metal>/ring-N.jpg)"""
import os, sys, numpy as np
from PIL import Image
from scipy import ndimage
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import spsolve
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/'
src=open(R+'tools/make_ring_photos.py').read(); ns={'__file__':R+'tools/make_ring_photos.py'}; exec(src[:src.index('def erase_curved')],ns); tint=ns['tint']
SRC,OUT=sys.argv[1],sys.argv[2]
LINE={1:(589,509),2:(572,602),3:(567,574),4:(566,619),5:(560,670)}     # a point the loose wire's centre passes through (as on the photo it replaces)
TH={1:62,2:77,3:56,4:42,5:54}                                           # the loose wire's thickness at its end, in the frame
END=521                                                                 # where the loose wire ends, on every ring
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
TOP={1:[(300,537),(350,530.5),(400,521),(450,514),(500,506),(521,503),(560,495),(620,483)],      # roughly where the loose wire's upper edge runs (found exactly below)
     2:[(380,570.5),(400,569.5),(450,568.5),(500,567),(521,565.5),(560,562),(640,555)],
     3:[(262,580),(300,577),(350,571.5),(400,566),(450,559.5),(500,553),(521,550.5),(550,547),(620,537)],
     5:[(365,655),(400,655.5),(450,654),(500,651.5),(521,650),(550,648),(620,642)]}
def sstep(t): t=np.clip(t,0,1); return t*t*(3-2*t)
def shorten(a,n):
    """Only the loose wire is cut: its outline is followed exactly (lower edge B, upper edge T, both smooth curves), the piece
    of it left of END is replaced by floor, and its own rounded end is set at END. Everything above the wire's upper edge,
    the band above it included, is left pixel for pixel as it is."""
    g=gold(a); sx,sy=LINE[n]; xe=END; H,W=a.shape[:2]; th0=TH[n]
    bot={x:lowest(g,x) for x in range(150,sx+60)}; x=sx+40
    while bot[x-1]>=bot[x]-8: x-=1
    tip=x; xs=np.arange(tip+th0,sx+60); k=np.polyfit(xs,[bot[v] for v in xs],2); B=lambda v: np.polyval(k,v)      # the wire's lower edge
    while g[int(B(tip-1)-0.7*th0):int(B(tip-1)-0.3*th0),tip-1].any(): tip-=1
    rb=a[...,0]-a[...,2]; gd=ndimage.gaussian_filter(rb,0.7); rx,ry=zip(*TOP[n]); px=[];py=[]
    for x in range(int(tip+0.6*th0),int(xe+1.6*th0)):                   # the upper edge: where, coming down from the floor or the bright seam above, the gold of the wire starts
        yr=np.interp(x,rx,ry); rows=np.arange(int(yr-5),int(yr+6)); v=gd[rows,x]; i0=int(np.argmin(v[:7])); lo=v[i0]; hi=v[i0:].max()
        if hi-lo<15: continue
        i=i0+1
        while v[i]<lo+0.2*(hi-lo): i+=1
        px.append(x); py.append(rows[i-1]+(lo+0.2*(hi-lo)-v[i-1])/max(v[i]-v[i-1],1e-6))
    px=np.array(px,float); py=np.array(py); ok=np.ones(len(px),bool)
    for _ in range(3):
        kt=np.polyfit(px[ok],py[ok],3); ok=np.abs(np.polyval(kt,px)-py)<1.2
    T=lambda v: np.polyval(kt,v)
    r0=th0/2.0
    for _ in range(3): r0=(B(tip+r0)-T(tip+r0))/2.0
    xr=tip+r0; re=th0/2.0
    for _ in range(3): re=(B(xe+re)-T(xe+re))/2.0
    xq=xe+re; the=2*re; th=2*r0
    yy,xx=np.mgrid[:H,:W].astype(float); cols=np.arange(W,dtype=float)
    Tc=T(np.clip(cols,xr,xq+2*th0)); Bc=B(np.clip(cols,xr,None))
    clear=np.array([float((rb[int(Tc[x])-9:int(Tc[x])-3,x]<40).all()) if tip-20<=x<xq+40 else 0.0 for x in range(W)]); clear=ndimage.gaussian_filter1d(clear,6)
    U=Tc-1.0-5.0*clear                                                  # floor above the wire: a touch more is taken, so no outline of it stays; a band right above it: nothing above the wire's edge
    body=np.clip(yy-U[None,:]+0.5,0,1)*np.clip(Bc[None,:]+2.0-yy,0,1)*(xx<xq)
    shadow=(yy>=Bc[None,:])*(1-sstep((yy-Bc[None,:]-12)/22.0))*(1-sstep((xx-(xe-12))/(re+8)))
    al=np.maximum(body,shadow)*sstep((xx-(tip-36))/22.0)
    hole=al>0.003
    mn=a.min(-1); goldish=ndimage.binary_dilation(rb>45,iterations=2); fl=(rb<40)&(mn>185)&~goldish; Ff=fl.astype(float)
    af=np.stack([ndimage.gaussian_filter(a[...,c]*Ff,1.5) for c in range(3)],-1)/np.maximum(ndimage.gaussian_filter(Ff,1.5),1e-3)[...,None]
    known=fl&~hole
    ys,xs_=np.nonzero(hole); idx=-np.ones((H,W),int); idx[ys,xs_]=np.arange(len(ys)); N=len(ys); rows=[];cc=[];vals=[]; diag=np.full(N,1e-6); rhs=np.full((N,3),1e-6*250.0)
    for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
        y2=np.clip(ys+dy,0,H-1); x2=np.clip(xs_+dx,0,W-1); nb=idx[y2,x2]; isu=nb>=0; kn=known[y2,x2]&~isu; p=np.arange(N)
        rows+=list(p[isu]); cc+=list(nb[isu]); vals+=[-1.0]*int(isu.sum()); np.add.at(diag,p[isu],1.0); np.add.at(diag,p[kn],1.0); np.add.at(rhs,p[kn],af[y2[kn],x2[kn]])
    A=csr_matrix((vals+list(diag),(rows+list(range(N)),cc+list(range(N)))),shape=(N,N)); sol=np.stack([spsolve(A,rhs[:,c]) for c in range(3)],-1)
    fill=a.copy(); fill[ys,xs_]=sol; out=a*(1-al[...,None])+fill*al[...,None]
    # the wire's own end, set at the new end: the same pixels, each column slid along the wire and fitted to the wire's thickness there, fading into the wire on the right
    D=xe-tip; P=int(1.7*th0); yv=np.arange(H,dtype=float); moved=out.copy(); sls=B(xr+1)-B(xr); sld=B(xq+1)-B(xq)
    for x in range(tip-4,tip+P):
        xd=x+D; bs=B(x) if x>=xr else B(xr)+sls*(x-xr); bd=B(xd) if xd>=xq else B(xq)+sld*(xd-xq)
        ts=B(max(x,xr))-T(max(x,xr)); td=B(max(xd,xq))-T(max(xd,xq))
        for c in range(3): moved[:,xd,c]=np.interp(bs-(bd-yv)*ts/td,yv,a[:,x,c])
    Tq=T(np.clip(cols,xq,None)); Bq=B(np.clip(cols,xq,None)); cq=(T(xq)+B(xq))/2.0
    d=np.where(xx>=xq,np.minimum(yy-Tq[None,:],Bq[None,:]-yy),re-np.hypot(xx-xq,yy-cq))
    ca=np.clip(d+0.5,0,1)*(1-sstep((xx-(xe+0.75*th0))/(P-0.75*th0-2)))*(xx<xe+P-1)
    out=out*(1-ca[...,None])+moved*ca[...,None]
    if os.environ.get('BANDS_DEBUG'):
        dbg=a.copy()
        for x in range(tip-36,int(xq)+40):
            dbg[int(round(U[x])),x]=(255,0,0); dbg[int(round(B(max(x,xr)))),x]=(255,0,255)
        x0=max(0,tip-40); y0=int(T(xq))-40; y1=int(B(tip))+45; Z=3
        Image.fromarray(dbg[y0:y1,x0:int(xq)+60].astype(np.uint8)).resize(((int(xq)+60-x0)*Z,(y1-y0)*Z),Image.NEAREST).save(os.environ['BANDS_DEBUG']+f'/dbg-{n}.png')
        ch=np.abs(out-a).max(-1); above=(yy<U[None,:]-0.5)&(xx>tip-40)&(xx<xe+P+20)
        print('  ring',n,'tip',tip,'edge fit: used',int(ok.sum()),'of',len(ok),'thickness at end',round(th,1),'at new end',round(the,1),'| biggest change above the wire:',float(ch[above].max()))
    return out,(xe+TUCK,int(round(B(xe+TUCK)-the/2.0)))
for n in range(1,6):
    a=frame(n); tip,seat=wire_end(a,n)
    if tip<END-6: a,seat=shorten(a,n)
    print('ring',n,'wire ended at x',tip,'->',max(tip,END),'seat',seat)
    H,W=a.shape[:2]; yy,xx=np.mgrid[:H,:W]; e=np.clip(np.minimum(np.minimum(xx,W-1-xx),np.minimum(yy,H-1-yy))/40.0,0,1)
    a=255-(255-a)*np.where(gold(a),1.0,e)[...,None]
    for metal in ('gold','rose','silver'):
        os.makedirs(f'{OUT}/{metal}',exist_ok=True); px=a if metal=='gold' else tint(a,metal,None)
        Image.fromarray(np.clip(px,0,255).astype(np.uint8)).save(f'{OUT}/{metal}/ring-{n}.jpg',quality=93)
