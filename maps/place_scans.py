"""Finds where Geoscience Australia's scanned 1:100 000 and 1:50 000 topographic maps sit on
their scans, so TrackMap can place a sheet the user downloads straight from the publisher.

    python3 place_scans.py 100|50 all|COUNT SHARD/SHARDS OUT.jsonl     (needs numpy; tesseract for datums)

The scans have no position information, but their corners are at known latitudes and longitudes
and they carry a printed 1 km grid. This reads a few hundred rows of each uncompressed TIFF with
range requests (about 18 of its 300 MB), finds the map's four sides and the grid lines, and
fits six numbers taking map metres (Transverse Mercator on the sheet's own datum) to pixels.
Sheets from 1994 on may use either datum, so their printed notes are read as well.
Run by .github/workflows/place-scans.yml. The sheet list is scans.json.
"""
import sys,os,re,math,json,struct,http.client,threading,subprocess,concurrent.futures as cf
import numpy as np
ELL={'ANS':(6378160.0,1/298.25),'GRS80':(6378137.0,1/298.257222101)}
def utm(lat,lon,cm,ell):
    a,f=ELL[ell];n=f/(2-f);A=a/(1+n)*(1+n*n/4+n**4/64)
    al=[n/2-2*n*n/3+5*n**3/16,13*n*n/48-3*n**3/5,61*n**3/240]
    e=math.sqrt(f*(2-f));p=np.radians(lat);l=np.radians(np.asarray(lon)-cm)
    t=np.sinh(np.arctanh(np.sin(p))-e*np.arctanh(e*np.sin(p)));xi=np.arctan2(t,np.cos(l));et=np.arcsinh(np.sin(l)/np.hypot(t,np.cos(l)))
    x=et.copy() if hasattr(et,'copy') else et;y=xi.copy() if hasattr(xi,'copy') else xi
    for j,q in enumerate(al,1):
        x=x+q*np.cos(2*j*xi)*np.sinh(2*j*et);y=y+q*np.sin(2*j*xi)*np.cosh(2*j*et)
    return 500000+.9996*A*x,1e7+.9996*A*y
class Remote:
    def __init__(s,url):
        s.cache={};s.host,s.path=url.split('//')[1].split('/',1);s.path='/'+s.path;s.loc=threading.local();s.bytes=0;s.pool=cf.ThreadPoolExecutor(8);s.open()
    def rng(s,a,b):
        for k in range(5):
            try:
                if not getattr(s.loc,'c',None): s.loc.c=http.client.HTTPSConnection(s.host,timeout=30)
                s.loc.c.request('GET',s.path,headers={'Range':f'bytes={a}-{b}','User-Agent':'TrackMap-tools/1.0'});r=s.loc.c.getresponse();d=r.read()
                if r.status==206: s.bytes+=len(d);return d
                raise IOError(r.status)
            except Exception as x: s.loc.c=None;err=x
        raise err
    def open(s):
        h=s.rng(0,1023);e='<' if h[:2]==b'II' else '>';assert struct.unpack(e+'H',h[2:4])[0]==42,'not a plain TIFF'
        o=struct.unpack(e+'I',h[4:8])[0];b=h[o:] if o<400 else s.rng(o,o+2000);t={}
        for i in range(struct.unpack(e+'H',b[:2])[0]):
            k,ty,c,v=struct.unpack(e+'HHII',b[2+12*i:14+12*i])
            if ty==3 and c==1:v=struct.unpack(e+'H',b[10+12*i:12+12*i])[0]
            t[k]=(c,v)
        s.w,s.h=t[256][1],t[257][1];assert t[259][1]==1 and t[277][1]==3,'compressed or not RGB'
        c,v=t[273];s.off=v if c==1 else struct.unpack(e+'I',s.rng(v,v+3))[0]
        if c>1:
            l=struct.unpack(e+'I',s.rng(v+4*(c-1),v+4*(c-1)+3))[0];assert l==s.off+(c-1)*t[278][1]*s.w*3,'rows not in order'
    def rows(s,ys):
        ys=[int(y) for y in ys];new=sorted({y for y in ys if y not in s.cache})
        if new:
            for y,r in zip(new,s.fetch(new)):s.cache[y]=r
        return np.stack([s.cache[y] for y in ys])
    def fetch(s,ys):
        L=s.w*3;jobs=[]
        i=0
        while i<len(ys):
            j=i
            while j+1<len(ys) and ys[j+1]==ys[j]+1 and j-i<39:j+=1
            jobs.append((ys[i],ys[j]));i=j+1
        R=s.pool.map(lambda q:s.rng(s.off+q[0]*L,s.off+(q[1]+1)*L-1),jobs)
        return np.concatenate([np.frombuffer(r,'u1').reshape(-1,s.w,3) for r in R])
class Local(Remote):
    def __init__(s,p): s.cache={};s.f=np.memmap(p,'u1','r');s.bytes=0;s.pool=cf.ThreadPoolExecutor(1);s.open()
    def rng(s,a,b): s.bytes+=b-a+1;return s.f[a:b+1].tobytes()
def dark(rgb): return 255-rgb.min(2).astype('f4')*.5-rgb.mean(2,dtype='f4')*.5
def ln(d,ax,k=7):   # thin dark line across the given axis
    a=np.roll(d,k,ax);b=np.roll(d,-k,ax);return np.clip(np.minimum(d-a,d-b),0,90)
def fat(l,r,ax):
    o=l.copy()
    for k in range(1,r+1):o=np.maximum(o,np.maximum(np.roll(l,k,ax),np.roll(l,-k,ax)))
    return o
def place(src,box,mpp=6.35,ell='ANS',step=1000,dbg=False):
    W,S,E,N=box;cm=math.floor(((W+E)/2)/6)*6+3;H,Wd=src.h,src.w
    E0,N0=utm((S+N)/2,(W+E)/2,cm,ell);E0=float(E0);N0=float(N0)
    e1,n1=utm(N,(W+E)/2,cm,ell);e2,n2=utm(S,(W+E)/2,cm,ell);conv=math.atan2(e1-e2,n1-n2)
    la=np.linspace(S,N,60);lo=np.linspace(W,E,60)
    L=[utm(la,np.full(60,W),cm,ell),utm(la,np.full(60,E),cm,ell)];B=[utm(np.full(60,N),lo,cm,ell),utm(np.full(60,S),lo,cm,ell)]
    def tf(s,d):  # map metres (from centre) → page px offsets
        c,q=math.cos(conv+d)*s,math.sin(conv+d)*s
        return np.array([[c,-q],[-q,-c]])
    def app(M,x,y):return M[0,0]*(x-E0)+M[0,1]*(y-N0),M[1,0]*(x-E0)+M[1,1]*(y-N0)
    ys=np.linspace(60,H-60,90).astype(int);im=src.rows(ys);v=ln(dark(im),1);vf=fat(v,4,1)
    ymid=0;best=None
    # frame height in px, map can sit anywhere: treat slopes about the page's row "yc"
    s0=1/mpp;hh=(n1-n2)*s0
    for yc in ([H/2] if hh>H*.8 else [hh/2+300,H/2,H-hh/2-300]):
        for d in np.radians(np.arange(-.8,.81,.04)):
            M=tf(s0,d);pr=[]
            for x,y in L:
                px,py=app(M,x,y);o=np.argsort(py);pr.append(np.interp(ys-yc,py[o],px[o],left=np.nan,right=np.nan))
            ok=~(np.isnan(pr[0])|np.isnan(pr[1]))
            acc=[]
            for q in pr:
                a=np.zeros(Wd,'f4')
                for i in np.where(ok)[0]:
                    a+=np.roll(vf[i],-int(round(q[i])))   # a[c]: line at c+q
                acc.append(a/ok.sum())
            hw=np.mean([-pr[0][ok].mean(),pr[1][ok].mean()])
            for sc in np.arange(-.008,.0081,.001):
                k=int(round(hw*sc));t=np.minimum(np.roll(acc[0],k),np.roll(acc[1],-k))
                lo_,hi_=int(hw*.97),int(Wd-hw*.97)
                if hi_<=lo_:continue
                j=lo_+int(t[lo_:hi_].argmax())
                if best is None or t[j]>best[0]:best=(float(t[j]),j,d,s0*(1+sc),yc)
    sc1,cx,d,s,yc=best;M=tf(s,d)
    # top and bottom: where along the rows both side lines are present
    pr=[]
    for x,y in L:
        px,py=app(M,x,y);p=np.polyfit(py,px,1);pr.append(cx+np.polyval(p,ys-yc))
    pres=np.array([min(vf[i][np.clip(int(pr[0][i])+np.arange(-8,9),0,Wd-1)].max(),vf[i][np.clip(int(pr[1][i])+np.arange(-8,9),0,Wd-1)].max()) for i in range(len(ys))])
    p2=(pres>25).astype(float);hh=(n1-n2)*s;gap=ys[1]-ys[0]
    c=np.arange(int(hh/2),int(H-hh/2)+1,8) if H>hh else np.array([H//2]);sco=[(p2[(ys>k-hh/2)&(ys<k+hh/2)].sum()-p2[(ys<k-hh/2)|(ys>k+hh/2)].sum()) for k in c];sco=np.array(sco)
    good=c[sco>=sco.max()-.5];lo_y,hi_y=good.min()-gap,good.max()+gap
    # narrow the top edge down with a few more rows before reading a whole band
    # (each top corner has its own row, because the frame is tilted on the page)
    tx,ty=app(M,*B[0]);corner=(ty[0],ty[-1])
    def side(k,off):
        x,y=L[k];px,py=app(M,x,y);o=np.argsort(py);return cx+np.interp(off,py[o],px[o])
    for _ in range(2):
        cand=np.linspace(lo_y,hi_y,14);g=cand[1]-cand[0]
        if g<3:break
        sc=np.zeros(15)
        for k in (0,1):
            yy=np.clip((cand+corner[k]).round().astype(int),0,H-1);q=fat(ln(dark(src.rows(yy)),1),4,1)
            w=np.array([q[i][np.clip(int(side(k,yy[i]-(lo_y+hi_y)/2))+np.arange(-9,10),0,Wd-1)].max()>25 for i in range(14)]).astype(int)
            sc+=[w[i:].sum()+(1-w[:i]).sum() for i in range(15)]
        i=int(np.argmax(sc));m=np.where(sc>=sc.max()-1)[0]
        lo_y,hi_y=cand[0]+(m.min()-1)*g-8,cand[0]+m.max()*g+8
    # read a contiguous band wherever the top edge could be, then the bottom
    def band(i,lo_y,hi_y,more=0):
        px,py=app(M,*B[i]);a=int(max(0,lo_y+py.min()-12-more));b=int(min(H-1,hi_y+py.max()+12));yy=np.arange(a,b+1);im=src.rows(yy);h=ln(dark(im),0);hf=fat(h,2,0)
        inx=np.clip((cx+np.interp(np.linspace(0,59,1500),np.arange(60),px)).round().astype(int),0,Wd-1);ry=np.interp(np.linspace(0,59,1500),np.arange(60),py)
        cs=np.arange(int(lo_y),int(hi_y)+1);r=[]
        for k in cs:
            j=(k+ry).round().astype(int)-a;q=(j>=0)&(j<len(yy));r.append(hf[j[q],inx[q]].mean() if q.sum()>900 else 0)
        r=np.array(r);return cs[r.argmax()],float(r.max()),yy,im
    cyt,st,yt,imt=band(0,lo_y,hi_y)
    if st<30:
        q=band(0,cyt-110,cyt+130)
        if q[1]>st:cyt,st,yt,imt=q
    cyb,sb,yb,imb=band(1,cyt-45,cyt+45,110)
    if min(st,sb)<20 or abs(cyb-cyt)>=38:   # start again from whichever edge is clearer
        if sb>st:
            cyt,st,yt,imt=band(0,cyb-60,cyb+60)
        else:
            cyb,sb,yb,imb=band(1,cyt-120,cyt+120,110)
    cy=cyt
    # joint affine from side lines, top/bottom and the printed grid
    A=np.array([[M[0,0],M[0,1],cx],[M[1,0],M[1,1],cy]])
    # x was found about row yc, move it to cy
    dx=0
    allv=[(ys,v)];ht=ln(dark(imt),0);hb=ln(dark(imb),0);vt=ln(dark(imt),1);vb=ln(dark(imb),1)
    ge=np.arange(math.ceil((E0-29000)/step)*step,E0+29000,step);gn=np.arange(math.ceil((N0-29500)/step)*step,N0+29500,step)
    def P(x,y):return A[0,0]*(x-E0)+A[0,1]*(y-N0)+A[0,2],A[1,0]*(x-E0)+A[1,1]*(y-N0)+A[1,2]
    def peak(arr,c,r):
        i=int(round(c))
        if i-r<0 or i+r>=len(arr):return None
        w=arr[i-r:i+r+1];b=int(w.argmax())
        if w[b]<14:return None
        q=w[max(0,b-2):b+3];return i-r+max(0,b-2)+float((q*np.arange(len(q))).sum()/q.sum())
    out=None
    for it,(r,use) in enumerate([(14,0),(8,0),(6,1),(4,1),(3,1)]):
        rowsX=[];rx=[];rowsY=[];ry=[];gx=[];gy=[]
        sub=np.arange(0,len(yt),6)
        for yy,vv in ((ys,v),(yt[sub],vt[sub]),(yb[sub[sub<len(yb)]],vb[sub[sub<len(yb)]])):
            for li,(x,y) in enumerate(L):
                px,py=P(x,y);o=np.argsort(py);q=np.interp(yy,py[o],px[o],left=np.nan,right=np.nan);yn=np.interp(yy,py[o],y[o]);xn=np.interp(yy,py[o],x[o])
                for i in np.where(~np.isnan(q))[0]:
                    f=peak(vv[i],q[i],r)
                    if f is not None:rowsX.append((xn[i]-E0,yn[i]-N0,1));rx.append(f);gx.append(0)
            if use:
                for g in ge:
                    pa=P(g,N0-28000);pb=P(g,N0+28000)
                    for i in range(0,len(yy),2):
                        t=(yy[i]-pb[1])/(pa[1]-pb[1]);y=N0+28000-t*56000;x=pa[0]*t+pb[0]*(1-t)
                        el=np.interp(y,L[0][1],L[0][0]);er=np.interp(y,L[1][1],L[1][0])
                        if not(el+150<g<er-150) or not(np.interp(g,B[1][0],B[1][1])+100<y<np.interp(g,B[0][0],B[0][1])-100):continue
                        f=peak(vv[i],x,r)
                        if f is not None:rowsX.append((g-E0,y-N0,1));rx.append(f);gx.append(1)
        for yy,hh_,(x,y) in ((yt,ht,B[0]),(yb,hb,B[1])):
            px,py=P(x,y);xi=np.linspace(0,59,400)
            for q in xi:
                X=int(np.interp(q,np.arange(60),px));Y=np.interp(q,np.arange(60),py)
                if not 0<=X<Wd:continue
                f=peak(hh_[:,X],Y-yy[0],r)
                if f is not None:rowsY.append((np.interp(q,np.arange(60),x)-E0,np.interp(q,np.arange(60),y)-N0,1));ry.append(f+yy[0]);gy.append(0)
            if use:
                for g in gn:
                    for u in np.arange(E0-27000,E0+27000,140):
                        X,Y=P(u,g)
                        if not(yy[0]+r<Y<yy[-1]-r):continue
                        if not(np.interp(g,L[0][1],L[0][0])+100<u<np.interp(g,L[1][1],L[1][0])-100) or not(np.interp(u,B[1][0],B[1][1])+90<g<np.interp(u,B[0][0],B[0][1])-90):continue
                        f=peak(hh_[:,int(X)],Y-yy[0],r)
                        if f is not None:rowsY.append((u-E0,g-N0,1));ry.append(f+yy[0]);gy.append(1)
        res=[]
        for k,(a,b) in enumerate(((rowsX,rx),(rowsY,ry))):
            if len(b)<30:return dict(ok=False,why='few lines',sc1=sc1,st=st,sb=sb)
            a=np.array(a);b=np.array(b);sca=np.array([1e-4,1e-4,1]);w=np.ones(len(b))
            for _ in range(10):
                sol=np.linalg.lstsq((a*sca)*w[:,None],b*w,rcond=None)[0];e=b-(a*sca)@sol;w=1/np.sqrt(1+(e/.8)**2)
            A[k]=sol*sca;res.append((a,e,np.array(gx if k==0 else gy)))
    sx=math.hypot(A[0,0],A[1,0]);sy=math.hypot(A[0,1],A[1,1])
    r_=dict(ok=True,A=A.tolist(),E0=E0,N0=N0,cm=cm,page=[Wd,H],edge=round(sc1,1),top=round(st,1),bot=round(sb,1),dcy=int(cyb-cyt),fit=[round(sx*mpp,5),round(sy*mpp,5)],
        skew=round(math.degrees(math.atan2(A[1,0],A[0,0])+conv),3),shear=round(math.degrees(math.atan2(A[1,0],A[0,0])-math.atan2(A[0,1],-A[1,1]) if 0 else (A[0,0]*A[0,1]+A[1,0]*A[1,1])/(sx*sy)),3),
        MB=round(src.bytes/1e6,1))
    for nme,(a,e,g) in zip('xy',res):
        for q,l in ((0,'edge'),(1,'grid')):
            z=e[g==q];r_[f'{l}_{nme}']=[len(z),round(float(np.median(z)),2) if len(z) else None,round(float(np.median(np.abs(z))),2) if len(z) else None]
    return r_
def notes(src,r):
    """The lines about datums in the margins, read with tesseract."""
    A=np.array(r['A']);W,S,E,N=r['box'];la=[S,S,N,N];lo=[W,E,W,E]
    x,y=utm(np.array(la),np.array(lo),r['cm'],r['ell']);P=A@np.stack([x-r['E0'],y-r['N0'],np.ones(4)])
    a,b,c,d=int(P[0].min())-60,int(P[0].max())+60,int(P[1].min())-60,int(P[1].max())+60
    boxes=[(b,0,src.w,src.h),(0,d,src.w,src.h),(0,0,a,src.h)];out=[]
    for x0,y0,x1,y1 in boxes:
        x0,y0=max(0,x0),max(0,y0)
        if x1-x0<700 or y1-y0<500:continue
        im=[]
        for k in range(y0,y1-399,400):
            R=src.pool.map(lambda j:np.frombuffer(src.rng(src.off+j*src.w*3,src.off+(j+40)*src.w*3-1),'u1').reshape(40,src.w,3)[:,x0:x1],range(k,k+400,40))
            im+= [q.mean(2).astype('u1') for q in R]
        g=np.concatenate(im);p=f'/tmp/n{os.getpid()}.pgm'
        with open(p,'wb') as f:f.write(b'P5 %d %d 255\n'%(g.shape[1],g.shape[0])+g.tobytes())
        t=subprocess.run(['tesseract',p,'-','--psm','11','--dpi','400'],capture_output=True,text=True,timeout=150).stdout
        out+=[l.strip() for l in t.split('\n') if re.search(r'datum|geodetic|spheroid|GDA|AGD|map grid',l,re.I)]
        if out:break
    return out[:12]
def job(a):
    import time,signal
    def late_(*_):raise TimeoutError('took too long')
    signal.signal(signal.SIGALRM,late_);signal.alarm(300)
    s,mpp=a;t=time.time();r=dict(ok=False)
    try:
        src=Remote(s['url']);late=(s['year'] or 1990)>=1994;best=None
        for ell in (('ANS','GRS80') if late else ('ANS',)):
            q=place(src,s['box'],mpp=mpp,ell=ell);q['ell']=ell
            if not q['ok']:r=q;continue
            q['misfit']=abs(q['grid_y'][1] or 0)+abs(q['edge_y'][1] or 0)
            if best is None or q['misfit']<best['misfit']:best,q['other']=q,(best or {}).get('misfit')
            else:best['other']=q['misfit']
        r=best or r;r['box']=s['box']
        if late and r['ok']:
            src.cache={}
            try:r['notes']=notes(src,r)
            except Exception as x:r['notes_problem']=repr(x)[:120]
        r['MB']=round(float(src.bytes)/1e6,1)
    except Exception as x:r.update(ok=False,why=repr(x)[:160])
    signal.alarm(0);r.update(s,secs=round(time.time()-t,1));return r
if __name__=='__main__':
    import multiprocessing as mp,random
    scale,count,shard,out=sys.argv[1:5];i,n=map(int,shard.split('/'))
    J=[s for s in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'scans.json'))) if s['scale']==scale]
    random.Random(2).shuffle(J);J=(J if count=='all' else J[:int(count)])[i::n]
    with mp.Pool(5) as p,open(out,'w') as f:
        for k,r in enumerate(p.imap_unordered(job,[(s,6.35 if scale=='100' else 3.175) for s in J])):
            f.write(json.dumps(r,default=float)+'\n');f.flush()
            print(k+1,len(J),r['num'],r['year'],'ok' if r['ok'] else r.get('why'),r.get('top'),r.get('bot'),r.get('fit'),r.get('notes'),r['secs'],flush=True)
