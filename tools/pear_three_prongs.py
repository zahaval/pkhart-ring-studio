"""The pear bottom stone with three prongs instead of six (Penina, December 2026): the prong at the point and the two on
the shoulders of the rounded end stay; the two at the widest part and the one at the very bottom are taken off. Where a
prong sat over the stone, the stone is filled in with its own facets from a little further along its edge (same distance in
from the edge, blended in without a seam); where it stuck out past the stone, the picture is made clear. The bottom prong
sat over the very foot of the stone, so that foot comes from the largest pear, which never had a prong there (scaled to fit).
Works on the cut images themselves (img/bottom/<metal>/pear-NNN.png), all three sizes and metals; the file sizes stay the same.
usage: pear_three_prongs.py SRC_DIR OUT_DIR   (each holding gold/ rose/ silver/)"""
import os, sys, numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import ConvexHull
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import spsolve
SRC,OUT=sys.argv[1],sys.argv[2]
disk=lambda q:(np.hypot(*np.mgrid[-q:q+1,-q:q+1])<=q)
def bil(img,ys,xs):
    return np.stack([ndimage.map_coordinates(img[...,c],[ys,xs],order=1,mode='nearest') for c in range(img.shape[-1])],-1)
D=np.asarray(Image.open(f'{SRC}/gold/pear-100.png').convert('RGBA')).astype(float); Da=D[...,:3]; Dal=D[...,3]/255.0; Dcx=(Dal.shape[1]-1)/2.0
Dyb=float(np.nonzero(Dal[:,int(Dcx)-2:int(Dcx)+3].max(1)>0.5)[0].max()); Dw=float((Dal>0.5).sum(1).max())      # the largest pear: its foot and its width
for size in ('030','070','100'):
    im=np.asarray(Image.open(f'{SRC}/gold/pear-{size}.png').convert('RGBA')).astype(float); a=im[...,:3]; al=im[...,3]/255.0; H,W=al.shape
    r,g,b=a[...,0],a[...,1],a[...,2]; mx=a.max(-1); mn=a.min(-1); sat=(mx-mn)/np.maximum(mx,1)
    gold=(r-b>60)&(sat>0.40)&(r>150)&(g>95)&(g<r-10)&(al>0.3); gl,gk=ndimage.label(ndimage.binary_closing(gold,structure=disk(3))); beads=[]
    for q in range(1,gk+1):
        py,px=np.nonzero(gl==q)
        if len(py)>=150: beads.append((px.mean(),py.mean(),np.sqrt(len(py)/np.pi)*1.22+1.0))
    yy,xx=np.mgrid[:H,:W].astype(float); allb=np.zeros((H,W),bool)
    for bx,by,br in beads: allb|=np.hypot(xx-bx,yy-by)<br+6
    clean=ndimage.binary_opening((al>0.5)&~allb,structure=disk(5)); cl,ck=ndimage.label(clean); clean=cl==(1+int(np.argmax(ndimage.sum(clean,cl,range(1,ck+1)))))
    ys,xs=np.nonzero(clean); hp=np.stack([xs,ys],1)[ConvexHull(np.stack([xs,ys],1)).vertices]
    hm=Image.new('L',(W,H),0); ImageDraw.Draw(hm).polygon([tuple(p) for p in hp.tolist()],fill=255); shape=np.asarray(hm)>0; sal=ndimage.gaussian_filter(shape.astype(float),1.3)
    wid=shape.sum(1); yw=float(np.argmax(ndimage.gaussian_filter1d(wid.astype(float),4))); xsr=np.nonzero(shape[int(yw)])[0]; cx=(xsr.min()+xsr.max())/2.0; piv=(cx,yw)
    tip=min(beads,key=lambda t:t[1]); rest=[t for t in beads if t is not tip]
    centre=[t for t in rest if abs(t[0]-cx)<0.15*W]; sides=[t for t in rest if t not in centre]
    left=sorted([t for t in sides if t[0]<cx],key=lambda t:t[1]); right=sorted([t for t in sides if t[0]>cx],key=lambda t:t[1])
    off=centre+left[:-1]+right[:-1]                                    # off: the bottom one and each side's upper one; the lowest on each side stays
    print(size,'prongs',len(beads),'-> taken off',len(off),[(round(t[0]),round(t[1])) for t in off],'kept',[(round(t[0]),round(t[1])) for t in beads if t not in off])
    # how far the stone's edge is from the pivot in each direction
    ang=np.linspace(-np.pi,np.pi,1441); rad=np.zeros_like(ang)
    for i,t in enumerate(ang):
        d=np.arange(0,max(H,W),0.5); px=np.clip(piv[0]+d*np.cos(t),0,W-1); py=np.clip(piv[1]+d*np.sin(t),0,H-1); ins=ndimage.map_coordinates(sal,[py,px],order=1)>0.5; rad[i]=d[np.nonzero(ins)[0].max()]
    rof=lambda t: np.interp((t+np.pi)%(2*np.pi)-np.pi,ang,rad)
    new=a.copy(); nal=al.copy(); zones=np.zeros((H,W))
    for bx,by,br in off:
        dist=np.hypot(xx-bx,yy-by); zone=dist<br+7; m=np.clip((br+7-dist)/3.0,0,1); zones=np.maximum(zones,np.clip((br+19-dist)/3.0,0,1))
        if (bx,by,br) in centre:                                       # the bottom one: the foot of the largest pear, scaled to this one and set where its outline meets this one's
            sc=float(shape.sum(1).max())/Dw; yb0=float(np.nonzero(shape[:,int(cx)-2:int(cx)+3].max(1))[0].max()); ring=(dist>=br+7)&(dist<br+26); best=None
            for dyb in np.arange(-6,18,0.5):
                sy=Dyb+(yy-(yb0+dyb))/sc; sx=Dcx+(xx-cx)/sc; inb=(sy>=0)&(sy<=Dal.shape[0]-1)&(sx>=0)&(sx<=Dal.shape[1]-1)
                da=ndimage.map_coordinates(Dal,[sy,sx],order=1,mode='nearest')*inb; e=np.abs(da-sal)[ring].sum()
                if best is None or e<best[0]: best=(e,dyb,da,sy,sx)
            _,dyb,sal_z,sy,sx=best; srcp=bil(Da,sy,sx); print('   foot from the largest pear: scale',round(sc,3),'set',dyb,'px below the bridged outline')
        else:                                                           # a side one: from the edge just above it, towards the point
            step=2.5*(br+7)/np.hypot(bx-piv[0],by-piv[1]); dth=step if bx<cx else -step
            th=np.arctan2(yy-piv[1],xx-piv[0]); rr=np.hypot(xx-piv[0],yy-piv[1]); ts=th+dth; rs=rr/np.maximum(rof(th),1)*rof(ts)
            srcp=bil(a,piv[1]+rs*np.sin(ts),piv[0]+rs*np.cos(ts)); sal_z=sal
        dom=zone&(sal_z>0.02); ok=shape&~zone&~allb                    # blend with no seam: the copied facets keep their detail, their level is matched all round the patch
        ys_,xs_=np.nonzero(dom); idx=-np.ones((H,W),int); idx[ys_,xs_]=np.arange(len(ys_)); N=len(ys_); rows=[];cols=[];vals=[]; diag=np.full(N,1e-4); rhs=np.zeros((N,3)); dif=a-srcp
        for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
            y2=np.clip(ys_+dy,0,H-1); x2=np.clip(xs_+dx,0,W-1); nb=idx[y2,x2]; isu=nb>=0; kn=ok[y2,x2]&~isu; p=np.arange(N)
            rows+=list(p[isu]); cols+=list(nb[isu]); vals+=[-1.0]*int(isu.sum()); np.add.at(diag,p[isu],1.0); np.add.at(diag,p[kn],1.0); np.add.at(rhs,p[kn],dif[y2[kn],x2[kn]])
        A=csr_matrix((vals+list(diag),(rows+list(range(N)),cols+list(range(N)))),shape=(N,N)); corr=np.stack([spsolve(A,rhs[:,c]) for c in range(3)],-1)
        wz=np.clip((br+7-dist)/3.5,0,1)[ys_,xs_][:,None]                # fading into the stone's own facets at the patch's rim
        new[ys_,xs_]=new[ys_,xs_]*(1-wz)+np.clip(srcp[ys_,xs_]+np.clip(corr,-60,60),0,255)*wz
        ma=np.clip((br+40-dist)/22.0,0,1) if (bx,by,br) in centre else np.clip((br+16-dist)/6.0,0,1); nal=np.where(sal_z<nal,nal*(1-ma)+sal_z*ma,nal*(1-m)+sal_z*m)       # nothing of the prong left outside the stone's outline
    near=np.zeros((H,W),bool)
    for bx,by,br in off: near|=np.hypot(xx-bx,yy-by)<br+45
    tidy=ndimage.gaussian_filter(ndimage.binary_opening(nal>0.5,structure=disk(5)).astype(float),1.0); nal=np.where(near,np.minimum(nal,np.clip(tidy*2,0,1)),nal)   # no spur left on the outline where a prong was
    for metal in ('gold','rose','silver'):
        o=np.asarray(Image.open(f'{SRC}/{metal}/pear-{size}.png').convert('RGBA')).astype(float); z=np.minimum(zones,1.0)[...,None]
        rgb=o[...,:3]*(1-z)+new*z; os.makedirs(f'{OUT}/{metal}',exist_ok=True)
        Image.fromarray(np.dstack([np.clip(rgb,0,255),np.clip(nal,0,1)*255]).astype(np.uint8),'RGBA').save(f'{OUT}/{metal}/pear-{size}.png',optimize=True)
