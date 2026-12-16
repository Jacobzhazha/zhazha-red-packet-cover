"""Silent looping miniature stages, evaluated at time t in turns. Python 3.9+."""
from math import cos, sin, pi, tau, ceil
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageEnhance, ImageFilter, ImageOps


def _mix(a, b, t):
    t = min(1., max(0., t))
    return tuple(round(u + (v - u) * t) for u, v in zip(a, b))


def _smooth(x):
    x = max(0., min(x, 1.))
    return x*x*x*(10 - 15*x + 6*x*x)


def _window(t, a, b, c, d):
    return _smooth((t-a)/(b-a)) * _smooth((d-t)/(d-c))


def _circle(draw, x, y, r, color=None, outline=None, width=1):
    draw.ellipse((x-r, y-r, x+r, y+r), fill=color, outline=outline, width=width)


def _star(draw, x, y, radius, color, n=4, angle=0., ratio=.22):
    pts = []
    for j in range(2*n):
        a = (j/n)*pi + angle
        r = radius if j % 2 == 0 else radius*ratio
        pts.append((x+r*cos(a), y+r*sin(a)))
    draw.polygon(pts, fill=color)


def _light(size, x, y, rx, ry, dark, light, power=2):
    # A smooth field evaluated on a small grid keeps CPU work independent of canvas area.
    a, b = np.ogrid[0:1:240j, 0:1:180j]
    f = np.exp(-power*(((a-y)/ry)**2+((b-x)/rx)**2))[..., None]
    rgb = np.array(dark)*(1.-f)+np.array(light)*f
    return Image.fromarray(np.clip(rgb, 0, 255).astype('uint8')).resize(size, Image.Resampling.BICUBIC)


def _bead(draw, x, y, r, gold, shade, white):
    _circle(draw, x, y+r*.22, r, shade)
    _circle(draw, x, y, r, _mix(gold, shade, .30))
    _circle(draw, x-r*.09, y-r*.17, r*.85, gold)
    _circle(draw, x-r*.29, y-r*.42, r*.34, white)


def _take(path, size, background=False):
    with Image.open(Path(path)) as im:
        im = ImageOps.exif_transpose(im).convert('RGBA')
    if not im.getchannel('A').getbbox():
        raise ValueError('透明素材没有可见像素，请检查 alpha 通道。')
    if background:
        return ImageOps.fit(im, size, Image.Resampling.LANCZOS, centering=(.5, .52))
    bbox = im.getbbox()
    im = im.crop(bbox)
    s = min(size[0]/im.width, size[1]/im.height)
    return im.resize((max(1, round(im.width*s)), max(1, round(im.height*s))), Image.Resampling.LANCZOS)


def _shadow(layer, blur, opacity=100):
    mask = layer.getchannel('A').filter(ImageFilter.GaussianBlur(blur))
    mask = mask.point([int(v*opacity/255) for v in range(256)])
    pic = Image.new('RGBA', layer.size, (27, 1, 10, 0))
    pic.putalpha(mask)
    return pic


class _Stage:
    def __init__(self, preset, assets, size, palette, seed):
        self.kind = preset
        self.w, self.h = size
        w, h = self.w, self.h
        self.cx, self.cy = w*.5, h*.565
        self.base, self.gold, self.red = [
            ImageColor.getrgb(palette.get(k, v))[:3] for k, v in
            [('base', '#48091d'), ('gold', '#f8c66b'), ('accent', '#f43535')]]
        self.ivory = _mix(self.gold, (255, 255, 246), .74)
        self.dark = _mix(self.base, (12, 4, 21), .68)
        self.rim = _mix(self.gold, self.base, .54)
        bg = _light(size, .5, .565, .68, .48, self.dark, _mix(self.red, self.base, .25))
        self.hero = self.fore = self.orn = None
        if preset != 'bloom':
            if not (assets.get('background') or assets.get('hero')):
                raise ValueError('请为 portal / theatre 提供 background 或 hero。没有图像素材时可选 bloom。')
            if assets.get('background'):
                layer = _take(assets['background'], size, True)
                bg.paste(layer, mask=layer.getchannel('A'))
            else:
                self._hall(bg)
            if assets.get('hero'):
                hero = self.hero = _take(assets['hero'], (w*.64, h*.39))
                self.hero_shadow = _shadow(hero, w*.008)
            if assets.get('foreground'):
                self.fore = _take(assets['foreground'], size, True)
                if self.fore.getchannel('A').getextrema()[0] > 240:
                    raise ValueError('前景不透明，会盖住主图。请换透明前景，或将整幅图设为 background。')
            if assets.get('ornament'):
                self.orn = _take(assets['ornament'], (w*.18, h*.13))
            # Keep the avatar and greeting readable over a light background.
            y = np.arange(h)/h
            alpha = (np.clip((.42-y)*4.4, 0, .7)*255).astype('uint8')
            veil = Image.fromarray(alpha[:, None]).resize(size)
            bg.paste(self.dark, (0, 0, w, h), veil)
            if preset == 'portal':
                self._doors(bg)
            else:
                self._curtains()
        else:
            self._silk(bg)
        self.bg = bg
        rng = Random(seed)
        self.lights = [(rng.random(), rng.random(), rng.random(), rng.random()) for _ in range(46)]

    def _hall(self, bg):
        w, h, x, y = self.w, self.h, self.cx, self.cy
        d = ImageDraw.Draw(bg)
        for n in range(4):
            _circle(d, x, y, w*(.318+.018*n), outline=_mix(self.gold, self.base, .32+.14*n), width=1+int(n==0))
        for j in range(6):
            yy = h*(.7+.036*j)
            ridge = [(i*w/80, yy-w*(.05*sin(i*.16+j)+.029*cos(i*.09-j)+.012*sin(i*.26+j*3))) for i in range(81)]
            d.polygon(ridge+[(w,h),(0,h)], fill=_mix(self.red, self.dark, .32+j*.125))
            d.line(ridge, fill=_mix(self.gold, self.base, .28+j*.12), width=max(1, int(w*.002)))

    def _doors(self, bg):
        # A printed door texture and its reflected counterpart. Each panel pivots
        # around its outer edge into the set. Perspective is recomputed per frame.
        w, h = self.w, self.h
        r, y0, y1 = round(w*.46), int(h*.252), int(h*.877)
        H = y1-y0
        self.hinge = (w//2-r, y0, r, H)
        dark, red, gold = self.dark, self.red, self.gold
        back = ImageDraw.Draw(bg)
        for i in range(3):
            off = i*.012*w
            back.rectangle((w*.5-r-off, y0-off, w*.5+r+off, y1+off),
                           outline=_mix(gold, dark, .34*i), width=max(1, round(w*.003)))
        leaf = _light((r, H), .88, .5, 1.35, .86, self.base, _mix(red, self.base, .12)).convert('RGBA')
        d = ImageDraw.Draw(leaf)
        for j in range(13):
            xx = r*(j+.5)/13
            d.line((xx, 0, xx, H), fill=_mix(self.red, self.base, .62), width=1)
        for s, c, k in [(0, dark, .028), (.010, self.rim, .014), (.020, gold, .003),
                        (.047, self.base, .018), (.055, self.rim, .010), (.083, gold, .003)]:
            off = int(r*s)
            d.rectangle((off, off, r-off-1, H-1-off), outline=c, width=max(1, round(r*k)))
        for row in range(6):
            for col in range(4):
                if row in (2,3) and col==3:
                    continue
                x, y = r*(.165+.212*col), H*(.108+.1568*row)
                _bead(d, x, y, r*.022, gold, dark, self.ivory)
        x, y = r*.79, H*.502
        for i in range(12):
            u = tau*i/12
            _circle(d, x+r*.091*cos(u), y+r*.091*sin(u), r*.031, self.rim, gold)
        _bead(d, x, y, r*.08, gold, self.rim, self.ivory)
        for a, b, c in [(.014, .04, dark), (0,.033, self.rim), (-.006,.016, gold), (-.011,.005,self.ivory)]:
            _circle(d, x, y+r*(.103+a), r*.089, None, c, max(1, int(r*b)))
        _bead(d, x, y, r*.038, gold, self.rim, self.ivory)
        self.panel = leaf
        # Header and sill cover the cut edges of the moving panels.
        edge = Image.new('RGBA', (w,h))
        d = ImageDraw.Draw(edge)
        for top in (True, False):
            yy = y0 if top else y1
            d.rectangle((0, 0 if top else yy, w, yy if top else h), fill=self.base if top else dark)
            for offset, col, thickness in [(0, dark,.019),(.012,self.rim,.006),(.017,gold,.002),(.026,dark,.009)]:
                v = yy+(-1 if top else 1)*w*offset
                d.line((0,v,w,v), fill=col, width=max(1,int(w*thickness)))
        for i in range(0, 23):
            xx = w*i/22
            d.line((xx,0,xx,y0-.035*w), fill=_mix(dark,self.base,.68), width=max(1,int(.003*w)))
        # Bronze bracketwork decorates only the outer edges of the lintel.
        for side in (-1, 1):
            xx = w*.5+side*w*.412
            for j in range(4):
                yy = y0 - (.059+.022*j)*w
                width = w*(.105-.012*j)
                points=[(xx-width,yy), (xx-width*.65,yy+.01*w),
                        (xx+width*.65,yy+.01*w),(xx+width,yy)]
                d.line(points,fill=_mix(self.rim,self.base,.35+j*.12),
                       width=max(1,round(w*.005)),joint='curve')
        col_width = w//2-r
        for side in (0,1):
            x0 = side*(w-col_width)
            x1 = x0+col_width
            d.rectangle((x0,y0,x1,y1),fill=self.dark)
            d.rectangle((x0+col_width*.07,y0,x1-col_width*.07,y1),fill=self.base)
            d.rectangle((x0+col_width*.2,y0,x1-col_width*.2,y1),fill=_mix(red,self.base,.19))
            d.line((x0+col_width*.4,y0,x0+col_width*.4,y1),fill=self.rim,width=max(1,round(w*.003)))
        self.edge = edge

    def _swing(self, frame, openness):
        left, y, r, h = self.hinge
        a = (.008+.465*openness)*pi
        # Inverse planar homography: x = r + (u*cos(a)-r)/(1 + u*sin(a)/f).
        m = sin(a)/(r*3.7)
        c = cos(a)+r*m
        width = min(r+1, max(2, ceil(r+(r*cos(a)-r)/(1+r*m))))
        coeff = (1/c, 0, 0, -(h/2)*m/c, 1, 0, -m/c, 0)
        panel = self.panel.transform((width,h), Image.Transform.PERSPECTIVE,
                                     coeff, Image.Resampling.BICUBIC)
        panel = ImageEnhance.Brightness(panel).enhance(1.-.26*openness)
        frame.paste(panel, (left,y), panel)
        frame.paste(ImageOps.mirror(panel), (self.w-left-width, y), ImageOps.mirror(panel.getchannel('A')))
        # The moving stile has physical thickness and an inner rim lit from behind.
        d = ImageDraw.Draw(frame)
        y2 = (h/2)*(1-1/(1+r*m))
        for xx in (left+width-1, self.w-left-width):
            d.line((xx,y+y2,xx,y+h-y2), fill=self.rim, width=max(1, int(.021*r*sin(a))))
            d.line((xx,y+y2,xx,y+h-y2), fill=self.ivory, width=max(1,int(r*.005)))
        frame.paste(self.edge, mask=self.edge)

    def _curtains(self):
        w, h = self.w, self.h
        rw = ceil(w*.61)
        mat = _light((rw,h), .73,.58,.88,.53, self.base, _mix(self.red,self.base,.25)).convert('RGBA')
        d = ImageDraw.Draw(mat)
        for j in range(46):
            x = j*rw/45
            d.line((x, h*.05, x, h), fill=_mix(self.gold,self.base,.84), width=max(1,int(w*.001)))
        for j in range(9):
            x, y = rw*.401, h*(.6+.007*j)
            _circle(d, x, y, rw*(.30+.012*j), outline=_mix(self.gold,self.red,.22+.08*j), width=max(1,round(w*.002)))
        for j in range(22):
            a = tau*j/22
            _star(d, rw*(.401+.24*cos(a)), h*.6+rw*.24*sin(a), rw*(.014+.004*(j%3)), self.gold, angle=a)
        # Papercut blossom medallion in the centre of each wing.
        x,y=rw*.401, h*.6
        for i in range(8):
            ang=tau*i/8
            pts=[]
            for j in range(33):
                u=j*pi/16
                a=ang+.31*sin(u)
                rad=rw*(.10+.085*cos(u))
                pts.append((x+rad*cos(a),y+rad*sin(a)))
            d.polygon(pts,fill=_mix(self.red,self.base,.25),outline=self.gold,width=max(1,round(w*.002)))
            d.line((x,y,x+rw*.139*cos(ang),y+rw*.139*sin(ang)),fill=self.gold,width=1)
        _bead(d,x,y,rw*.04,self.gold,self.rim,self.ivory)
        # Scalloped, nested wings pull away to reveal the independent lifting tray.
        shape = Image.new('L', mat.size)
        s = ImageDraw.Draw(shape)
        s.rectangle((0,0,w*.435,h),fill=255)
        for k in range(-1,9):
            yy = h*(.06+.13*k)
            _circle(s,w*.421,yy,w*.131,255)
            for j in range(6):
                radius=w*(.128-j*.005)
                x0=w*.421
                d.arc((x0-radius,yy-radius,x0+radius,yy+radius),-44,44,
                      fill=_mix(self.gold,self.base,j*.135),width=max(1,int(w*.002)))
        mat.putalpha(shape)
        shadow = _shadow(mat, w*.014, 160)
        wing = Image.new('RGBA',(mat.width+round(w*.04), h))
        wing.alpha_composite(shadow, (round(.028*w),0))
        wing.alpha_composite(mat)
        self.wings = (wing, ImageOps.mirror(wing))
        self.apron = Image.new('RGBA',(w,h))
        d = ImageDraw.Draw(self.apron)
        for i in range(4):
            yy = h*(.79+.038*i)
            pts = [(u*w/120, yy-w*(.075+.029*sin(i+u*.19))*(abs(u/60-1)**1.2)) for u in range(121)]
            d.polygon(pts+[(w,h),(0,h)],fill=_mix(self.red,self.dark,.28+i*.215))
            d.line(pts,fill=_mix(self.gold,self.base,i*.18),width=max(1,int(.003*w)))

    def _show(self, t):
        w,h = self.w,self.h
        frame = self.bg.copy()
        open_ = _window(t,.005,.387,.718,1.)
        if self.kind == 'theatre':
            lift = _window(t,.13,.47,.702,.925)
        else:
            lift = 1.
        if self.hero:
            actor = self.hero
            px, py = round((w-actor.width)/2), round(self.cy-actor.height/2 + (1-lift)*h*.445)
            frame.paste(self.hero_shadow,(px+round(w*.009),py+round(h*.016)),self.hero_shadow)
            frame.paste(actor,(px,py),actor)
        if self.kind == 'portal':
            self._swing(frame,open_)
        else:
            offset = round(w*.48*open_)
            l, r = self.wings
            frame.paste(l,(-offset,0),l)
            frame.paste(r,(w-r.width+offset,0),r)
            frame.paste(self.apron,mask=self.apron)
        if self.fore:
            frame.paste(self.fore,mask=self.fore)
        if self.orn:
            obj = self.orn
            angle = .20*sin(2*tau*t+.1)*(.7+.3*cos(tau*t))
            ax, ay = w*.811, h*.292
            x, y = ax+sin(angle)*h*.123, ay+cos(angle)*h*.123
            ImageDraw.Draw(frame).line((ax,ay,x,y), fill=self.gold, width=max(1,round(w*.002)))
            obj = obj.rotate(angle*180/pi,resample=Image.Resampling.BICUBIC,expand=True)
            frame.paste(obj,(round(x-obj.width*.5),round(y-obj.height*.11)),obj)
        return frame

    def _silk(self, bg):
        w,h,x,y = self.w,self.h,self.cx,self.cy
        d = ImageDraw.Draw(bg)
        r = min(w*.353,h*.214)
        self.radius = r
        # Echoes of woven ruyi heads on a dark satin field.
        step = w/10
        for k in range(-2,ceil(h/(step*.6))+1):
            for j in range(-1,11):
                px = (j+.5*(k%2))*step
                py = k*step*.60
                c = bg.getpixel((min(w-1,max(0,int(px))),min(h-1,max(0,int(py)))))
                for s in (.42,.37,.29,.23):
                    rad = s*step
                    d.arc((px-rad,py-rad,px+rad,py+rad),207,333,fill=_mix(c,self.gold,.055),width=1)
        # The outermost strands sit behind the petals.
        for i in range(19):
            wave = []
            for j in range(141):
                u = j/140.
                v = .644 + .27*(i/18)+.062*sin(u*6.2+i*.071)+.033*cos(u*8+i*.084)
                wave.append((w*u,h*v))
            d.line(wave,fill=_mix(self.gold,self.base,.66+.22*cos(i*.31)),width=max(1,int(.001*w)))
        for i in range(3):
            for j in range(4):
                ang = (-pi*.5+j*pi*.5)
                rw = (1.31+i*.052)*r
                d.arc((x-rw,y-rw,x+rw,y+rw),ang*180/pi+36,ang*180/pi+54,
                      fill=_mix(self.gold,self.base,.47+i*.18),width=max(1,round(r*.005)))
        for k,opacity in [(1.07,.1),(1.103,.42),(1.172,.76)]:
            _circle(d,x,y,r*k,outline=_mix(self.gold,self.base,opacity),width=max(1,round(.005*r)))
        for j in range(120):
            a = j*tau/120
            sz = (.027 if j%5==0 else .012)*r
            px,py = x+1.143*r*cos(a),y+1.143*r*sin(a)
            if j%5==0:
                _star(d,px,py,sz,self.gold,angle=a)
            else:
                _circle(d,px,py,sz*.32,self.rim)
        for sign in (-1,1):
            for i in range(3):
                xx,yy = x+sign*(.458-.028*i)*w, h*(.305+.03*i+.04*(i==1))
                d.line((xx,0,xx,yy),fill=_mix(self.gold,self.base,.48+i*.17),width=max(1,round(.001*w)))
                _bead(d,xx,yy,w*.006,self.gold,self.rim,self.ivory)
                _star(d,xx,yy+w*.02,w*.017,self.gold,ratio=.37)
        # Ordered silk grain is stationary and does not flicker or eat the bit budget.
        u, v = np.ogrid[:h,:w]
        arr = np.asarray(bg).astype(np.int16)
        arr += ((((u + v*2) % 5) - 2)//2).astype(np.int16)[:,:,None]
        bg.paste(Image.fromarray(arr.clip(0,255).astype('uint8')))

    def _petal(self, d, ring, azimuth, q, turn):
        # Each half-petal is a folded 3-D surface. The fold spreads, curls and
        # catches a moving specular streak as the base rotates on its own axis.
        ang = (.30,.245,.15)[ring]+q*(1.29,1.11,1.01)[ring]
        length = (1.,.82,.58)[ring]
        width = (.213,.224,.189)[ring]
        co,si = cos(azimuth),sin(azimuth)
        ct,st = cos(.246),sin(.246)
        cx,cy,r = self.cx,self.cy,self.radius
        veins = [[] for _ in range(5)]
        n = 28
        for j in range(n+1):
            u = j/n
            breadth = width*sin(pi*u)**.78*(.75+.56*u)*(.47+.53*q)
            bend = sin(u*pi)*(.081+.092*q)
            radial = .045 + u*length*sin(ang) + .078*sin(pi*u)*q
            depth = u*length*cos(ang) + .106*ring + bend + q*(u**7)*.147
            for vein, v in zip(veins,(-1.,-.59,0.,.59,1.)):
                a = radial-.052*(v**2)*sin(pi*u)
                b = v*breadth
                e = depth + (.083*(v*v)-.038*abs(v))*sin(pi*u)
                xx,yy = a*co-b*si, a*si+b*co
                k = r*5.2/(5.2-yy*st-e*ct)
                vein.append((cx+xx*k,cy+(yy*ct-e*st)*k))
        left, lvein, spine, rvein, right = veins
        shine = max(0.,cos(azimuth+turn*2-.4))**5
        tint = .5+.5*cos(azimuth*2-turn)
        shadow = _mix(self.base,self.dark,.41)
        foil = _mix(self.gold,self.ivory,.16+.59*shine)
        red = _mix(self.red, self.gold, ring*.19 + .12*shine)
        # Draw both sides from foot to tip in narrow strips.
        for j in range(n):
            u=(j+.5)/n
            light=.39+.59*sin(u*1.9)
            spec=.13*(cos(5*u+azimuth-turn*2+.6)**12)+.23*shine*(u**2)
            front=_mix(_mix(shadow,red,light),foil,u**3*.38+spec)
            c1=_mix(front, self.gold, (.08+.22*tint)*u)
            c2=_mix(front, self.base, (.44-.23*tint)*(1.-u*.26))
            d.polygon([left[j],spine[j],spine[j+1],left[j+1]],fill=c1)
            d.polygon([spine[j],right[j],right[j+1],spine[j+1]],fill=c2)
        w=max(1,round(r*.0043))
        for side in (left,right):
            d.line(side,fill=foil,width=w+1,joint='curve')
        d.line(spine,fill=_mix(foil,red,.26),width=w,joint='curve')
        for side in (lvein, rvein):
            d.line(side[n//5:n-2],fill=_mix(foil,red,.36),width=w,joint='curve')
        tx,ty=spine[-3]
        _circle(d,tx,ty,r*.012,foil)
        if shine>.72:
            _star(d,*spine[-1],r*(shine-.72)*.156,self.ivory)

    def _flower(self, t):
        frame=self.bg.copy()
        x,y,r = self.cx,self.cy,self.radius
        d=ImageDraw.Draw(frame)
        turn=tau*t
        # One orbit per loop. Twelve pendants move through alternating ellipses.
        for k in range(12):
            a = k*tau/12+turn/6
            b = 1.012+.031*cos(6*a-turn)
            px,py = x+r*b*cos(a),y+r*b*sin(a)
            for j in range(4):
                aa=a-.024*(j+1)
                _circle(d,x+r*b*cos(aa),y+r*b*sin(aa),r*(4-j)*.003,_mix(self.gold,self.base,.21*j))
            _bead(d,px,py,r*.018,self.gold,self.rim,self.ivory)
        # Looping azimuth: return to initial position before the next frame cycle.
        yaw = .078*sin(turn-.75) + .055*sin(turn*2-.05)
        for ring,n in enumerate((12,10,8)):
            angles=[tau*j/n+(.0,.296,.015)[ring] for j in range(n)]
            for base_angle in sorted(angles, key=sin):
                a=base_angle+yaw*(1.-ring*.8)
                delay = .05*ring+.021*(1.+cos(3*a))
                q = _window(t,.014+delay,.397+delay,.685-delay*.41,.998-delay)
                self._petal(d, ring, a, q, turn)
        # Gold stamens and lacquer jewel, revealed last.
        z = _window(t,.27,.56,.69,.875)
        r0 = r*(.059+z*.115)
        yc = y-.052*r
        for i in range(18):
            a = tau*i/18-yaw
            px,py = x+cos(a)*r0*1.55, yc+sin(a)*r0*1.55
            d.line((x,yc,px,py),fill=self.gold,width=max(1,round(.007*r)))
            _bead(d,px,py,r0*.1,self.gold,self.rim,self.ivory)
        for frac,col in [(1.13,self.dark),(1.06,self.gold),(.97,self.rim),(.88,self.ivory),(.80,self.gold),(.54,self.rim)]:
            _circle(d,x,yc,r0*frac,col)
        _bead(d,x,yc,r0*.46,self.red,self.dark,self.gold)
        _star(d,x-r0*.18,yc-r0*.21,r0*(.19+.08*cos(turn*4)),self.ivory)
        for i in range(12):
            a=tau*i/12+turn/3
            _circle(d,x+.729*r0*cos(a),yc+.729*r0*sin(a),r0*.043,self.rim)
        for j in range(4):
            a=turn+pi*j*.5
            _star(d,x+r*1.074*cos(a),y+r*1.074*sin(a),r*(.034+.024*cos(a*4)),self.ivory)
        return frame

    def __call__(self, t):
        t = float(t)%1.
        frame = self._flower(t) if self.kind == 'bloom' else self._show(t)
        d = ImageDraw.Draw(frame, 'RGBA')
        for px,py,phase,s in self.lights:
            h = (py-t)%1.
            intensity = sin(h*pi)**2*(.48+.52*cos((t*2+phase)*tau)**2)
            size = (.002+.007*s)*self.w*intensity
            if size<.84:
                continue
            x = (px+.026*cos((t+phase)*tau))*self.w
            y = (.34+h*.52)*self.h
            distance=max(abs(x-self.cx)/(self.w*.20),abs(y-self.cy)/(self.h*.14))
            intensity *= _smooth((distance-.91)*3.)
            if intensity>.04:
                _star(d,x,y,size,self.ivory+(round(231*intensity),),angle=t*tau)
        return frame


def create(preset: str, assets: dict, size: tuple, palette=None, seed=23):
    """Return an order-independent RGB renderer. t=0.62 is the suggested poster."""
    if preset not in ('portal','theatre','bloom'):
        raise ValueError('请选择 portal、theatre 或 bloom。')
    if preset == 'bloom' and max(size)<=1600:
        # Supersample ink filaments, which would otherwise shimmer in motion.
        render = _Stage(preset, {}, (size[0]*2, size[1]*2), palette or {}, seed)
        return lambda t: render(t).resize(size, Image.Resampling.LANCZOS)
    return _Stage(preset, assets or {}, size, palette or {}, seed)
