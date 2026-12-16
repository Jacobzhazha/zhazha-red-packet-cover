"""Portable cut-paper animation graph. JSON data only; all files local to the scene."""
import math, json
from pathlib import Path
from PIL import Image,ImageOps,ImageFilter

def number(value,lo,hi):
    if type(value) not in (int,float) or not lo<=value<=hi:
        raise ValueError(f'数值 {value} 不在 {lo} 到 {hi} 范围内')
    return float(value)

def pair(item,lo=0,hi=1):
    if not isinstance(item,list) or len(item)!=2:raise ValueError('坐标须是 [x, y]')
    return tuple(number(v,lo,hi) for v in item)

def move(p,x,y,angle):
    a,b=p;c=math.cos(angle);s=math.sin(angle)
    return x+a*c-b*s,y+a*s+b*c

def source(folder,name):
    if not isinstance(name,str) or Path(name).is_absolute():raise ValueError('图层须使用场景目录内的相对路径')
    path=(folder/name).resolve()
    if folder not in path.parents or not path.is_file():raise ValueError('素材不在场景目录内或文件不存在')
    return path

def check(scene):
    data=json.loads(scene.read_text(encoding='utf-8-sig'))
    if not isinstance(data,dict) or set(data)!={'background','layers'} or not isinstance(data['layers'],list):
        raise ValueError('场景顶层应包含 background 和 layers')
    if not 1<=len(data['layers'])<=24:raise ValueError('需 1 到 24 个图层')
    images={'scene_background':source(scene.parent,data['background'])}
    ids=set();active=False
    for n,item in enumerate(data['layers']):
        if not isinstance(item,dict) or set(item)-{'id','file','parent','width','pivot','anchor','keys','z','shadow'}:
            raise ValueError('存在无法识别的图层参数')
        name=item['id']
        if not isinstance(name,str) or not name or name in ids:raise ValueError('图层 id 须非空且唯一')
        if 'parent' in item and item['parent'] not in ids:raise ValueError('父图层须在子图层前定义')
        ids.add(name)
        images[f'layer_{n}']=source(scene.parent,item['file'])
        pair(item['pivot']);pair(item['anchor'],-1,2)
        number(item['width'],.005,1.5);number(item.get('shadow',0),0,1)
        number(item.get('z',n),-100,100)
        keys=item['keys']
        if not 2<=len(keys)<=100 or keys[0][0]!=0 or keys[-1][0]!=1 or keys[0][1:]!=keys[-1][1:]:
            raise ValueError('首末相位须为 0 和 1，姿势须一致')
        last=-1
        for q,dx,dy,deg in keys:
            if number(q,0,1)<=last:raise ValueError('关键帧相位必须递增')
            last=q
            number(dx,-1,1);number(dy,-1,1);number(deg,-720,720)
            active=active or [dx,dy,deg]!=keys[0][1:]
    if not active:raise ValueError('图层没有动作，请加入中间姿势')
    return data,images

def tween(keys,t):
    for a,b in zip(keys,keys[1:]):
        if t<=b[0]:
            q=(t-a[0])/(b[0]-a[0]);q=q*q*(3-2*q)
            return [u*(1-q)+v*q for u,v in zip(a[1:],b[1:])]

def create(preset,assets,size,palette,seed):
    W,H=size
    data,paths=check(Path(assets['scene']))
    base=ImageOps.fit(ImageOps.exif_transpose(Image.open(paths['scene_background'])).convert('RGB'),size,method=Image.Resampling.LANCZOS)
    canvas={}
    for i,obj in enumerate(data['layers']):
        im=ImageOps.exif_transpose(Image.open(paths['layer_'+str(i)])).convert('RGBA')
        if im.getchannel('A').getextrema()[0]>220 or not im.getbbox():
            raise ValueError('活动部件需要有内容且带透明背景的图像')
        w=max(1,round(W*obj['width']));h=max(1,round(w*im.height/im.width))
        if h>H*2:raise ValueError('图层过高，请减小 width')
        obj['size']=(w,h)
        obj['pivot_px']=tuple(f*b for f,b in zip(obj['pivot'],obj['size']))
        obj['img']=im.resize((w,h),Image.Resampling.LANCZOS)
        obj.setdefault('z',i)
        canvas[obj['id']]=obj
    def frame(t):
        poses={};out=base.copy()
        for name,obj in canvas.items():
            dx,dy,a=tween(obj['keys'],float(t)%1)
            ax,ay=obj['anchor']
            if obj.get('parent'):
                par=canvas[obj['parent']];u,v,ang=poses[obj['parent']]
                pt=(ax*par['size'][0]-par['pivot_px'][0]+dx*W,ay*par['size'][1]-par['pivot_px'][1]+dy*H)
                x,y=move(pt,u,v,ang)
            else:x,y,ang=(ax+dx)*W,(ay+dy)*H,0
            poses[name]=(x,y,ang+math.radians(a))
        for name in sorted(canvas,key=lambda key:canvas[key]['z']):
            obj=canvas[name];w,h=obj['size'];px,py=obj['pivot_px'];x,y,angle=poses[name]
            corners=[move((a-px,b-py),x,y,angle) for a in (0,w) for b in (0,h)]
            X,Y=zip(*corners);left=math.floor(min(X))-3;top=math.floor(min(Y))-3
            box=(math.ceil(max(X))-left+3,math.ceil(max(Y))-top+3)
            c=math.cos(angle);s=math.sin(angle)
            transform=(c,s,px+c*(left-x)+s*(top-y),-s,c,py-s*(left-x)+c*(top-y))
            shape=obj['img'].transform(box,Image.Transform.AFFINE,transform,Image.Resampling.BICUBIC)
            if obj.get('shadow'):
                mask=shape.getchannel('A').point(lambda z:z*obj['shadow']).filter(ImageFilter.GaussianBlur(W*.006))
                out.paste((32,3,7),(left+round(W*.006),top+round(H*.009)),mask)
            out.paste(shape,(left,top),shape)
        return out
    return frame
