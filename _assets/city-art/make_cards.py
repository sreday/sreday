"""Lay a city drawing under the text of an event card, in the card's own brand colour.

    python make_cards.py <out folder> <card.png>=<city> [...]    city: nyc, san-francisco, london, amsterdam
    python make_cards.py <out folder> <card.png>=own:<px>:<boxes>   keep the card's own drawing, lowered by <px>;
                                                            boxes = top-bottom-left-right of logo, title, date, joined with +

The card's logo, title, date and FREE badge stay as they are. Look at the result before copying it over the card.
"""
import os, sys, numpy as np
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__))
TALL_OK={'london'}

def fit_bg(a, mask):
    H,W,_=a.shape; yy,xx=np.mgrid[0:H,0:W]; x=xx/W; y=yy/H
    A=np.stack([np.ones_like(x),x,y,x*x,x*y,y*y],-1)
    out=np.zeros_like(a)
    m=mask.copy()
    for c in range(3):
        mm=m.copy()
        for _ in range(4):
            coef,*_=np.linalg.lstsq(A[mm],a[...,c][mm],rcond=None)
            pred=A@coef; mm=m&(np.abs(a[...,c]-pred)<12)
        out[...,c]=pred
    return out

def text_box(a,bg):
    # rows with bright text in the centre column band, top part of card
    d=(a.mean(-1)-bg.mean(-1))
    H,W=d.shape
    rows=np.where((d[:, int(W*.3):int(W*.7)]>60).sum(1)>2)[0]
    rows=rows[rows<int(H*.75)]
    # group into lines; stop at first gap after which art begins (lines are close together)
    groups=[[rows[0]]]
    for r in rows[1:]:
        if r-groups[-1][-1]<=14: groups[-1].append(r)
        else: groups.append([r])
    return groups

def save(out,alpha,badge,a,out_dir,name):
    out=out*(1-alpha[...,None])+255*alpha[...,None]
    out[badge]=a[badge]
    Image.fromarray(np.clip(out,0,255).astype(np.uint8)).save(os.path.join(out_dir,name+'.png'),optimize=True)

def build(out_dir,p,city):
    name=os.path.splitext(os.path.basename(p))[0]
    im=Image.open(p).convert('RGB'); W,H=im.size; a=np.asarray(im).astype(float)
    # clean zone for bg fit: top 25% everywhere, plus sides above 55%
    yy,xx=np.mgrid[0:H,0:W]
    mask=((yy<H*.22)|(((xx<W*.12)|(xx>W*.88))&(yy<H*.5)))&~((xx>W*.8)&(yy<H*.32))
    bg=fit_bg(a,mask)
    # FREE badge: a white disc in the top right corner, kept as it is
    badge=np.zeros((H,W),bool)
    if a[8,W-8].min()>240: badge=(xx-742*W/800)**2+(yy-42*H/400)**2<(80*W/800)**2
    if city.startswith('own:'):
        _,dy,boxes=city.split(':'); dy=int(dy)
        boxes=[tuple(int(v) for v in b.split('-')) for b in boxes.split('+')]
        tmask=np.zeros((H,W),bool)
        for r0,r1,c0,c1 in boxes: tmask[r0-3:r1+4,c0-3:c1+4]=True
        alpha=np.clip((a-bg).max(-1)/np.maximum(255-bg.max(-1),1),0,1)*tmask
        res=(a-bg)*~badge[...,None]
        for r0,r1,c0,c1 in boxes:   # fill the text's place with the plain colour around it, so no patch travels down
            y0,y1,x0,x1=r0-3,r1+4,c0-3,c1+4
            ring=np.zeros((H,W),bool); ring[y0-4:y1+4,x0-4:x1+4]=True; ring&=~tmask
            res[y0:y1,x0:x1]=np.median(res[ring],0)
        low=np.zeros_like(res); low[dy:]=res[:H-dy]
        save(bg+low,alpha,badge,a,out_dir,name); print(name,'own drawing, lowered',dy); return
    groups=text_box(a,bg)
    # text block = groups in upper area; last text line = date
    lines=[g for g in groups if g[0]<H*.7]
    # date line: the third line group (logo, title, date) -> take groups up to 3 counting logo possibly split
    top=lines[0][0]; 
    # find date bottom: lines whose height < 40 and gap ok; take up to the line ending before skyline (use first 3-4 groups)
    blk=[g for g in lines if len(g)>6][:3]
    bottom=blk[-1][-1]
    tmask=np.zeros((H,W),bool)
    d=a.mean(-1)-bg.mean(-1)
    spans=[]
    for g in blk:
        r0,r1=max(g[0]-3,0),min(g[-1]+4,H)
        cols=np.where((d[r0:r1]>45).sum(0)>0)[0]
        runs=[[cols[0],cols[0]]]
        for c in cols[1:]:
            if c-runs[-1][1]<=28: runs[-1][1]=c
            else: runs.append([c,c])
        cx=W/2
        run=min(runs,key=lambda r:0 if r[0]<=cx<=r[1] else min(abs(r[0]-cx),abs(r[1]-cx)))
        tmask[r0:r1,max(run[0]-3,0):min(run[1]+4,W)]=True
        spans.append((run[0],run[1]))
    x0=min(s[0] for s in spans[-1:]) ; x1=max(s[1] for s in spans[-1:])
    tx0=min(s[0] for s in spans); tx1=max(s[1] for s in spans)
    # text alpha: whiteness over bg
    alpha=np.clip((a-bg).max(-1)/np.maximum(255-bg.max(-1),1),0,1)*tmask
    # art
    src=Image.open(os.path.join(HERE,city+'.png')).convert('L')
    best=None
    for sc in ((1.0,) if city in TALL_OK else (1.0,1.1,1.2,1.3)):
        aw=int(W*sc); ah=int(src.height*aw/src.width)
        Lf=np.asarray(src.resize((aw,ah),Image.LANCZOS)).astype(float)/255
        Lf=np.clip((Lf-0.10)/0.85,0,1)
        for xo in range(0,aw-W+1,10) if aw>W else [0]:
            L=Lf[:,xo:xo+W]
            def coltop(c0,c1):
                sub=L[:,max(c0,0):min(c1,W)]
                r=np.where((sub>0.18).sum(1)>0)[0]
                return r.min() if len(r) else ah
            off1=(bottom+24)-coltop(x0-30,x1+30)
            off2=max((g[-1]+22)-coltop(sp[0]-20,sp[1]+20) for g,sp in zip(blk,spans))
            if city in TALL_OK:   # a hero landmark may rise beside the text, not above y=30
                off4=max(30-coltop(0,W), blk[1][0]-coltop(tx0-20,tx1+20))
            else:
                off4=blk[1][0]-coltop(0,W)
            off=max(off1,off2,off4)
            # visible share of the art's body (rows below its median top)
            vis=H-off
            score=vis - 30*(sc-1)/0.1   # prefer less zoom
            if best is None or score>best[0]: best=(score,off,L,ah,sc,xo)
    _,off,L,ah,sc,xo=best
    canvas=np.zeros((H,W))
    for y in range(H):
        sy=y-off
        if 0<=sy<ah: canvas[y]=L[sy]
        elif sy>=ah: canvas[y]=L[ah-1]
    A=canvas*0.92
    out=bg*(1-A[...,None])+255*A[...,None]
    save(out,alpha,badge,a,out_dir,name)
    print(name,'scale',sc,'x',xo,'off',off, 'cropped rows', max(0,off+ah-H))

if __name__=='__main__':
    os.makedirs(sys.argv[1],exist_ok=True)
    for c in sys.argv[2:]:
        card,city=c.rsplit('=',1); build(sys.argv[1],card,city)
