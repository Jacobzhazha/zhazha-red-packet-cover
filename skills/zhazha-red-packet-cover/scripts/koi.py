"""Orthographic koi: constant-length spine, curved volume, scale lighting and swept fins.
Coordinates are in a 960-wide pond. No model calls or GPU dependencies.
"""
from math import sin,cos,pi,tau
import numpy as np
from PIL import Image,ImageDraw,ImageOps,ImageFilter,ImageColor

RES=Image.Resampling.LANCZOS
def unit(x):
    return x/np.maximum(1e-6,np.linalg.norm(x,axis=-1,keepdims=True))
def perp(x):
    return np.stack([-x[...,1],x[...,0]],-1)
def sat(x):
    return np.clip(x,0,1)
def color(a,b,f):
    f=np.asarray(f)[...,None]
    return np.asarray(a)*(1-f)+np.asarray(b)*f
def curve(ctrl,n=40):
    t=np.linspace(0,1,n)[:,None]; a,b,c,d=ctrl
    return a*(1-t)**3+b*(3*t*(1-t)**2)+c*(3*t*t*(1-t))+d*t**3
def points(a):
    return [tuple(p) for p in a]
def radius(s):
    return np.interp(s,[0,2,6,13,22,36,56,78,103,131,162,195,235,277,312,340,358,365],
                       [1,12,20,28,35,41,47,52,57,59,58,54,44,31,21,18,12,3])

def spine(t,phase):
    # Integrate a travelling wave of curvature, never stretch an image.
    a=t*tau+phase+.107*sin(2*t*tau+.4)+.028*sin(3*t*tau+phase)
    head=np.array([480+249*cos(a)+19*cos(2*a+.75),770+201*sin(a)+11*sin(3*a-.4)])
    s=np.arange(600)
    q=a-s/248
    theta=np.arctan2(-201*np.cos(q)-33*np.cos(3*q-.4),249*np.sin(q)+38*np.sin(2*q+.75))
    theta+=(.072+.60*(s/520)**1.75)*np.sin(tau*(3*t-s/423)+phase+.45)
    theta+=.055*np.sin(tau*(2*t-s/290)+phase)
    tangent=np.stack([np.cos(theta),np.sin(theta)],-1)
    path=np.vstack((head,head+tangent.cumsum(axis=0)))
    return path, tangent,perp(tangent)

def fins(im,sp,shift,phase,amber):
    path,T,N=sp
    # Two articulated caudal lobes plus paired pectoral and pelvic fins.
    hi=Image.new('RGBA',(im.width*2,im.height*2))
    d=ImageDraw.Draw(hi)
    def wing(inner,outer,style,side):
        root=np.linspace(0,1,len(inner))[:,None]
        count=50 if style==0 else 37
        for i in range(count):
            u=i/count; v=(i+1.25)/count
            def ray(f):
                p=inner*(1-f)+outer*f
                cut=.004*sin(f*22*pi)+.085*(1-f)**4+.088*f**8
                if style: cut+=.18*abs(f-.48)
                k=(1-cut)*(len(p)-1)
                j=int(k)
                last=p[j]+(p[j+1]-p[j])*(k-j)
                return 2*(np.vstack([p[:j+1],last])-shift)
            p,r=ray(u),ray(v)
            shine=sin(u*33+phase+side*.7)*.5+.5
            base=(255,169+int(65*shine),60+int(74*shine)) if amber else (255,210+int(32*shine),155+int(74*shine))
            d.polygon(points(np.vstack([p,r[::-1]])),fill=base+(int(138+60*shine),))
            if i%3==0 or i==count-1:
                d.line(points(p),fill=(255,238,173 if amber else 216,212),width=2 if i else 4)
            d.line(points(np.stack([p[-1],r[-1]])),fill=(255,234,163,233),width=3)
        d.line(points(ray(1)),fill=(255,234,162,243),width=4)
    for sign in [-1,1]:
        # Ribbon-like forked caudal fin; different effective lengths on each side.
        n=100
        q=np.linspace(0,1,n)
        def tail(end,amp):
            u=330+q*end
            j=u.astype(int);f=(u-j)[:,None]
            return (path[j]*(1-f)+path[j+1]*f)+(N[j]*(1-f)+N[j+1]*f)*sign*(3*(1-q)+np.sin(q*pi*.78)*amp*(.94+.08*sin(phase)) + 7*np.sin(q*pi*2+phase)*q)[:,None]
        wing(tail(191,3),tail(259 if sign>0 else 239,84),0,sign)
        for s,w,l in [(213,47,103),(84,86,145)]:
            n=N[s]*sign;v=T[s]
            flap=.89+.14*sin(phase+.8*sign+s*.008)
            p=path[s]+n*(radius(s)*.73)
            outer=curve([p,p+n*w*.63-v*17,p+n*w*flap+v*l*.45,p+n*w*flap+v*l*.89],72)
            inner=curve([p+v*25,p+n*9+v*l*.58,path[s+l]+N[s+l]*sign*radius(s+l),path[s+l]+N[s+l]*sign*(radius(s+l)+13)],72)
            wing(inner,outer,1,sign)
    im.alpha_composite(hi.resize(im.size,RES))

def body(im,sp,shift,phase,amber):
    path,T,N=sp
    # Nearest centreline on a coarse grid followed by continuous projection.
    a=np.maximum((path[:366].min(axis=0)-shift-68).astype(int),0)
    b=np.minimum((path[:366].max(axis=0)-shift+68).astype(int),im.size)
    w,h=b-a; off=shift+a
    yy,xx=np.mgrid[0:h,0:w].astype('f')
    x=xx+off[0];y=yy+off[1]
    cx,cy=x[::6,::6],y[::6,::6]
    dist=np.full(cx.shape,np.inf)
    idx=np.zeros(cx.shape,dtype=int)
    for k in range(0,366,10):
        ds=(cx-path[k,0])**2+(cy-path[k,1])**2
        idx[ds<dist]=k;dist=np.minimum(dist,ds)
    idx=idx.repeat(6,0).repeat(6,1)[:h,:w]
    for j in range(2):
        s=idx+(x-path[idx,0])*T[idx,0]+(y-path[idx,1])*T[idx,1]
        idx=np.clip(np.rint(s),0,365).astype(int)
    lat=(x-path[idx,0])*N[idx,0]+(y-path[idx,1])*N[idx,1]
    r=radius(s)
    ok=(s>=0)&(s<365)&(np.abs(lat)<=r+1)
    q=idx[ok];s=s[ok];r=r[ok];lat=lat[ok];v=lat/r
    z=np.sqrt(sat(1-v**2))
    dr=np.gradient(radius(np.arange(366)))[q]
    tx=T[q];nx=N[q]
    # Surface normals of a tapered tube under a fixed broad studio light.
    normal=unit(np.c_[nx*v[:,None]-tx*dr[:,None],z])
    def light(vec):return sat(normal@unit(np.array(vec,dtype=float)))
    l=light([-.63,-.72,1.]);spec=light([-.32,-.36,1.])**24
    gloss=light([.5,.21,1])**55
    f=(.43+.65*l+.09*z)[:,None]
    if amber:
        rgb=color([241,98,10],[255,192,49],z**1.9)
        rgb=color(rgb,[255,229,145],sat((np.abs(v)-.7)*4))
    else:
        rgb=color([240,170,122],[255,248,223],z**.78)
        wave=np.sin(s*.134+v*6)+.65*np.cos(s*.30-v*11)+.72*np.sin(s*.049+v*12)
        mask=np.minimum.reduce([((s-54)/28)**2+(v/.60)**2, ((s-147)/47)**2+((v-.32)/.78)**2+.23*wave,
          ((s-221)/25)**2+((v+.56)/.67)**2+.19*wave, ((s-290)/28)**2+((v-.19)/.91)**2+.25*wave])
        rgb=color(rgb,[238,49,15],sat((1-mask)*11))
    # Staggered arcs of overlapping scales and narrow specular rims.
    row=np.arcsin(np.clip(v,-1,1))*4.2
    col=s/11.7+.5*(np.floor(row)%2)
    u=(col%1-.45);k=row%1-.5
    arc=(u+.27*k*k*4+.5)%1-.5
    scales=sat((s-86-14*z)/15)*sat((348-s)/39)
    fleck=(.5+.5*np.sin(np.floor(col)*18.71+np.floor(row)*43.22+phase/3))**4
    rgb*=f*(1+scales*(-.23*np.exp(-(arc/.085)**2)+.10*np.cos(k*5)+.12*fleck))[:,None]
    rgb+=((.56*spec+.19*gloss)*(1-.47*scales)+scales*(.20+.55*fleck)*np.exp(-((arc+.13)/.092)**2))[:,None]*[145,149,145]
    rgb+=((np.abs(v)**12)*.94)[:,None]*[99,60,24]
    # Gills, lip and leading edge of the dorsal fin.
    gill=(s-95+26*v**2)
    rgb*=1-(np.exp(-(gill/1.6)**2)*sat((abs(v)-.26)*5)*.39)[:,None]
    rgb+=((np.exp(-((s-8+v*v*5)/2.3)**2)*.57)[:,None])*[60,47,37]
    # Liquid glints follow the surface instead of travelling with the scales.
    X,Y=xx[ok]+off[0],yy[ok]+off[1]
    rays=np.sin(X/44+Y/66+phase/3+np.sin(Y/53-phase*2/3))+np.cos(Y/29-phase/3+np.cos(X/47-phase/3))
    rgb+=np.exp(-(rays*8)**2)[:,None]*[16,18,22]
    pix=np.zeros((h,w,4),dtype=np.uint8)
    pix[ok]=np.c_[np.clip(rgb,0,255),255*sat(r-abs(lat)+.85)].astype(np.uint8)
    im.alpha_composite(Image.fromarray(pix),tuple(a))
    hi=Image.new('RGBA',(im.width*2,im.height*2));d=ImageDraw.Draw(hi)
    def dot(p,r,fill):
        x,y=(p-shift)*2; r*=2
        d.ellipse((x-r,y-r,x+r,y+r),fill)
    for side in (-1,1):
        p=path[40]+N[40]*side*37
        dot(p,10,(130,58,19));dot(p,8.6,(255,216,102));dot(p,6.8,(40,24,19))
        dot(p+[-2.6,-2.6],2.75,(255,255,241));dot(p+[3,3],1,(254,205,133))
        a0=path[9]+N[9]*side*19
        barb=curve([a0,a0-T[7]*18+N[9]*side*25,a0+T[7]*23+N[9]*side*22,a0+T[7]*36+N[9]*side*37])
        d.line(points((barb-shift)*2),fill=(255,222,137,225),width=3)
        dot(path[22]+N[22]*side*16,2.3,(161,83,38))
    u=np.arange(123,302); f=np.sin(np.linspace(0,pi,len(u)))
    edge=path[u]+N[u]*(f*(10+7*np.sin(phase-u/44)))[:,None]
    d.polygon(points((np.vstack([path[u],edge[::-1]])-shift)*2),fill=(243,148,47,175))
    d.line(points((edge-shift)*2),fill=(255,239,175,230),width=4)
    for j in range(0,len(u)-10,7):
        d.line(points((np.array([path[u[j]],edge[j+9]])-shift)*2),fill=(255,230,145,190),width=2)
    im.alpha_composite(hi.resize(im.size,RES))

def fish(pool,t,phase,amber,dy=0):
    sp=spine(t,phase);path,T,N=sp
    path[:,1]+=dy
    corner=np.int32(np.floor(path.min(axis=0)-165))
    size=tuple(np.int32(np.ceil(path.max(axis=0)+165-corner)))
    fish=Image.new('RGBA',size)
    beat=tau*3*t+phase
    fins(fish,sp,corner,beat,amber)
    body(fish,sp,corner,beat,amber)
    box=fish.getbbox();fish=fish.crop(box);corner=corner+box[:2]
    shadow=fish.getchannel('A').point(lambda a: int(a*.62)).filter(ImageFilter.GaussianBlur(13))
    pool.paste((49,0,4),tuple(corner+[12,28]),shadow)
    pool.paste(fish,tuple(corner),fish)
    return path

def create(preset, assets, size, palette, seed):
    if not assets.get('background'):
        raise ValueError('koi requires a pond background')
    # Keep the full pond width in a 3:5 story, with a taller set and no clipped tails.
    w,h=960,1600 if size==(720,1200) else 1280
    dy=92 if h==1600 else 0
    flowers=[(112,454,247),(862,1194,327)] if dy else [(72,414,217),(899,993,300)]
    pond=ImageOps.fit(Image.open(assets['background']).convert('RGB'),(w,h),method=RES)
    gold=ImageColor.getrgb(palette.get('gold','#ffde88'))
    petals=None
    if assets.get('ornament'):
        petals=Image.open(assets['ornament']).convert('RGBA')
        petals=petals.crop(petals.getbbox()).resize((325,325),RES)
    if petals and petals.getchannel('A').getextrema()[0]>240:
        raise ValueError('koi 的花朵请提供独立的透明 PNG')
    fg=ImageOps.fit(Image.open(assets['foreground']).convert('RGBA'),(w,h),method=RES) if assets.get('foreground') else None
    if fg and fg.getchannel('A').getextrema()[0]>240:
        raise ValueError('全幅前景须保留透明区域')
    rng=np.random.default_rng(seed)
    sparks=rng.uniform(0,1,(86,4))
    def frame(t):
        img=pond.copy()
        # A ring of caustics and slowly fading capillary waves in the wake.
        layer=Image.new('RGBA',(w,h));d=ImageDraw.Draw(layer)
        for j in range(2):
            sign=j*pi
            for k in range(6):
                past=(t*6-k)%6
                a=(t-past/6)*tau+sign
                if past>1.9:continue
                x=480+249*cos(a)+19*cos(2*a+.75);y=770+dy+201*sin(a)+11*sin(3*a-.4)
                r=26+past*86
                for dr,alpha in [(0,93),(7,52)]:
                    R=r+dr
                    d.ellipse((x-R,y-R*.92,x+R,y+R*.92),outline=gold+(int(alpha*sin(pi*past/1.9)),),width=2)
        img.paste(layer,(0,0),layer)
        tracks=[fish(img,t,0,False,dy),fish(img,t,pi,True,dy)]
        water=Image.new('RGBA',(w,h));d=ImageDraw.Draw(water)
        for j,(a,b,c,e) in enumerate(sparks):
            pos=tracks[j%2][int(286+a*303)]
            x,y=pos+[cos(tau*(t+b))*(64+87*c),sin(tau*(t+b))*(67+86*c)]
            r=1.1+2.8*e;f=(.5+.5*cos((3*t+c)*tau))
            d.ellipse((x-r,y-r,x+r,y+r),fill=gold+(int(185*f),))
            if j%7==0 and f>.66:
                length=r*4*(f-.66)*3
                d.polygon([(x-length,y),(x-1,y-1),(x,y-length*1.32),(x+1,y-1),(x+length,y),(x+1,y+1),(x,y+length*1.32),(x-1,y+1)],(255,247,210,int(235*f)))
        # Air pearls released along the wake; size, depth, highlight and life vary.
        for j in range(13):
            a,b,c,e=sparks[j]
            f=(t+a)%1
            x=480+(285+b*74)*cos(tau*c)+17*sin(f*tau+e)
            y=790+dy+(215+b*49)*sin(tau*c)-106*f
            r=(3+e*8)*sin(f*pi)**.7
            if r<1: continue
            alpha=int(218*sin(f*pi)**.6)
            d.ellipse((x-r,y-r,x+r,y+r),fill=(74,0,12,alpha//4),outline=(255,193,114,alpha//2))
            d.arc((x-r,y-r,x+r,y+r),192,264,fill=(255,249,191,alpha),width=max(1,int(r*.2)))
            d.arc((x-r,y-r,x+r,y+r),28,76,fill=(255,142,53,alpha),width=1)
        img.paste(water,(0,0),water)
        if petals:
            for j,(x,y,width) in enumerate(flowers):
                ang=tau*t+j*pi
                blossom=petals.resize((width,width),RES).rotate(37*j+sin(ang)*3,resample=Image.Resampling.BICUBIC,expand=True)
                loc=(round(x+6*cos(ang)-blossom.width/2),round(y+8*sin(ang)-blossom.height/2))
                m=blossom.getchannel('A').point(lambda p:p*.73).filter(ImageFilter.GaussianBlur(10))
                img.paste((55,0,6),(loc[0]+5,loc[1]+19),m);img.paste(blossom,loc,blossom)
        if fg:img.paste(fg,(0,0),fg)
        if size==(w,h):return img
        return ImageOps.fit(img,size,method=RES,centering=(.5,.5))
    return frame
