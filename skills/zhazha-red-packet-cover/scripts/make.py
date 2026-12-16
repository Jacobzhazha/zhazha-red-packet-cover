#!/usr/bin/env python3
"""Single local entry point. A video is supplied by the host; B/C render without cloud services."""
from pathlib import Path
import argparse, os, sys, json, shutil, subprocess as sp, tempfile, hashlib, importlib
from contextlib import redirect_stdout
from io import StringIO

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent.parent
VERSION="3.0.0"
def echo(data): print(json.dumps(data,ensure_ascii=False,indent=2))
def doctor():
    result={'version':VERSION,'python':sys.version.split()[0],'python_ok':sys.version_info>=(3,9)}
    for mod in ['PIL','numpy','imageio_ffmpeg']:
        try: result[mod]=importlib.import_module(mod).__version__
        except (ImportError,OSError,AttributeError):result[mod]=None
    result.update(encoder=False,fonts=False)
    try:
        import pack_cover as kit
        result['ffmpeg']=Path(kit.resolve_ffmpeg()).name
        chk=sp.run([kit.resolve_ffmpeg(),'-v','error','-encoders'],capture_output=True,timeout=12)
        result['encoder']=b' libx264 ' in chk.stdout
        for weight in ('bold','regular'):kit.load_font(weight,20)
        result['fonts']=True
    except Exception as e:result['detail']=str(e)
    result['ready']=bool(result['python_ok'] and result['PIL'] and result['numpy'] and result['encoder'] and hasattr(importlib.import_module('PIL.Image'),'Resampling'))
    result['host_check']='生图、视频生成权限和额度由宿主核对。本脚本不联网。'
    return result

def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def save_movie(frames,size,out,n,kind):
    w,h=size
    rate,cap={'video':(2250,2590),'story':(1180,1360),'preview':(3200,4000)}[kind]
    cmd=[kit.resolve_ffmpeg(),'-nostdin','-v','error','-f','rawvideo','-pixel_format','rgb24',
         '-video_size',f'{w}x{h}','-framerate','25','-i','pipe:0','-an','-c:v','libx264','-preset','medium',
         '-pix_fmt','yuv420p','-vf','setsar=1','-profile:v','high','-level','4.0',
         '-b:v',f'{rate}k','-maxrate',f'{cap}k','-bufsize',f'{cap}k',
         '-movflags','+faststart','-n',str(out)]
    count=0
    with sp.Popen(cmd,stdin=sp.PIPE) as proc:
        try:
            for frame in frames:
                if frame.size!=size:raise ValueError('渲染帧尺寸不匹配')
                proc.stdin.write(frame.convert('RGB').tobytes()); count+=1
        finally:
            proc.stdin.close()
        if proc.wait() or count!=n:raise ValueError(f'编码未完成，已写入 {count}/{n} 帧')
    if kind!='preview':
        test=kit.inspect_file(out,kind)
        if test['frames']!=n or not test['ok']:raise ValueError(test)

def decode(path):
    cmd=[kit.resolve_ffmpeg(),'-nostdin','-v','error','-xerror','-i',str(path),'-map','0:v:0','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    with sp.Popen(cmd,stdout=sp.PIPE) as dec:
        try:
            while True:
                data=dec.stdout.read(960*1280*3)
                if not data:break
                yield Image.frombytes('RGB',(960,1280),data)
            if dec.wait():raise RuntimeError('成片解码中断')
        finally:
            if dec.poll() is None:dec.terminate()

def invoke(action,output,**kw):
    with redirect_stdout(StringIO()):
        getattr(kit,'cmd_'+action)(argparse.Namespace(output=str(output),**kw))

def wrap(video,orn,sender,wish):
    pendant=Image.open(orn).convert('RGBA') if orn else None
    for im in decode(video):
        view=kit.render_official_2026_open_card(im,pendant,sender,wish)
        view=view.resize((702,1164),Image.Resampling.LANCZOS)
        frame=Image.new('RGB',(720,1280),'#23141B')
        frame.paste(view,(9,58),view)
        yield frame

def plan(opt):
    assets={k:Path(v).resolve() for k in ('background','hero','ornament','foreground','video','image','pendant') if (v:=getattr(opt,k))}
    if not 0<=opt.story<=15 or (opt.story and opt.story<1):raise ValueError('--story 取 1–15 秒，或省略')
    if opt.poster is None: opt.poster=.02 if opt.demo or opt.preset=='koi' else .62
    if opt.bubble_y is None: opt.bubble_y=.46 if opt.demo or opt.preset=='koi' else .3625
    if not 0<=opt.bubble_y<=.725:raise ValueError('--bubble-y 建议在 0 至 .725 之间')
    if not 0<=opt.poster<1:raise ValueError('--poster 取 [0, 1) 的相位')
    if not 0<=opt.start or not 0<=opt.span:raise ValueError('时间不能为负')
    preset=opt.preset
    if opt.scene or preset=='layers':
        if not opt.scene or preset not in (None,'layers') or opt.mode not in ('auto','B') or set(assets)-{'pendant'}:
            raise ValueError('分层模式需要 --scene，素材写入场景文件，除独立挂件外请勿与其他输入混用')
        import layers
        preset='layers'
        assets['scene']=Path(opt.scene).resolve()
        assets.update(layers.check(assets['scene'])[1])
    if opt.demo:
        if assets or preset or opt.mode not in ('auto','B'):raise ValueError('--demo 仅用于内置双鲤样片，请勿混入其他输入')
        preset='koi'
        assets={'background':ROOT/'templates/pond.jpg','ornament':ROOT/'templates/lotus.png','pendant':ROOT/'templates/lotus.png'}
    has_layers='scene' in assets or any(k in assets for k in ('background','hero','ornament','foreground'))
    mode=opt.mode
    if mode=='auto':
        if 'video' in assets or 'image' in assets: mode='D'
        elif has_layers or preset in ('portal','theatre','koi'):mode='B'
        else:mode='C'
    if mode in ('A','D'):
        if has_layers or preset:raise ValueError('视频或现成主图与分层场景请分开处理')
        if mode=='A' and not opt.video:raise ValueError('模式 A 需要宿主工具先生成原片，以 --video 交给本脚本')
        if not (opt.video or opt.image):raise ValueError('需要 --video 或 --image')
        if opt.image and opt.video:raise ValueError('请分别处理一份主素材')
        if opt.image and (opt.story or opt.motion_preview):raise ValueError('静态图需要先用 B 模式制作动画，例如 --preset portal --background 图.jpg')
    elif mode=='C':
        if has_layers or opt.video or opt.image or preset not in (None,'bloom'):raise ValueError('纯代码模式请使用 bloom，不混入主图或视频')
        preset='bloom'
    else:
        if opt.video or opt.image:raise ValueError('B 模式请使用 --background、--hero 或 --demo')
        preset=preset or 'theatre'
        if preset=='bloom' or not (assets.get('hero') or assets.get('background') or assets.get('scene')):raise ValueError('B 模式需要 --background 或 --hero；也可以改用 --demo 试跑')
        if preset=='koi' and (not assets.get('background') or assets.get('hero')):raise ValueError('锦鲤由程序绘制，请提供 --background 空池，省略 --hero')
    if not 1<=opt.pendant_width<=1040:raise ValueError('--pendant-width 须为 1–1040')
    if not opt.video and (opt.span or opt.start):raise ValueError('--start 和 --span 仅适用于视频原片')
    if bool(opt.author)!=bool(opt.prompt_file):raise ValueError('生成创作记录需要同时给出 --author 和 --prompt-file')
    if opt.prompt_file:assets['prompt_file']=Path(opt.prompt_file).resolve()
    for path in assets.values():
        if not path.is_file():raise FileNotFoundError(path)
    return mode,preset,assets

def run(opt,mode,preset,assets,tmp):
    p=tmp/'upload';v=tmp/'preview';p.mkdir();v.mkdir()
    video=p/'cover.mp4';story=p/'story.mp4';static=p/'cover.jpg';orn=p/'pendant-cover.png';bub=p/'pendant-bubble.png'
    palette={k:getattr(opt,k) for k in ('base','gold','accent') if getattr(opt,k)}
    assets_str={k:str(path) for k,path in assets.items()}
    records=[];warnings=[]
    if mode in ('B','C'):
        module=importlib.import_module(preset if preset in ('koi','layers') else 'stage')
        def render(size,n,out,kind):
            fun=module.create(preset,assets_str,size,palette,opt.seed)
            save_movie((fun(i/n) for i in range(n)),size,out,n,kind)
        render((960,1280),75,video,'video')
        if opt.story:render((720,1200),round(25*opt.story),story,'story')
    elif opt.video:
        invoke('video',video,input=assets_str['video'],start=opt.start,src_duration=opt.span,
               duration=3.0,bitrate=2200,crop_y_ratio=None,keep_audio=False)
        if opt.story:invoke('story',story,input=assets_str['video'],start=0.0,duration=opt.story,keep_audio=False)
    if video.is_file():
        poster=int(opt.poster*75)
        for i,frame in enumerate(decode(video)):
            if i==poster:kit.save_static_under_500kb(kit.smart_crop_3x4(frame),static)
        if i!=74:raise RuntimeError('动态封面必须为 75 帧')
    else:invoke('static',static,input=assets_str['image'],y_bias=.5)
    if 'pendant' in assets:
        for kind,path in (('cover',orn),('bubble',bub)):
            invoke('pendant',path,kind=kind,input=assets_str['pendant'],anchor='top-right',width=207 if opt.demo else opt.pendant_width,
                   height=86,offset_x=0,offset_y=0,rotate=0,skip_matte=False,matte_lo=12.,matte_hi=40.)
    for path,kind in [(static,'static'),(video,'video'),(story,'story'),(orn,'cover'),(bub,'bubble')]:
        if path.is_file():
            info=kit.inspect_file(path,kind)
            if not info['ok']:raise ValueError(info['errors'])
            info['file']=path.name;info['sha256']=digest(path);records.append(info)
    try:
        for weight in ('bold','regular'):kit.load_font(weight,24)
    except RuntimeError as ex:
        warnings.append(str(ex)+'，未输出中文预览或过程图。')
    else:
        invoke('preview',v/'layout.png',input=str(static),cover_pendant=str(orn) if orn.exists() else '',
               bubble_pendant=str(bub) if bub.exists() else '',bubble_y=opt.bubble_y,sender=opt.sender,wish=opt.wish)
        if opt.motion_preview and video.is_file():
            save_movie(wrap(video,orn if orn.exists() else None,opt.sender,opt.wish),(720,1280),v/'wechat.mp4',75,'preview')
        if opt.author:
            invoke('proof',v/'process.png',input=str(static),style=opt.theme or preset or mode,author=opt.author,
                   prompt=assets['prompt_file'].read_text(encoding='utf-8'),tool=opt.tool)
    journal={'version':VERSION,'mode':mode,'preset':preset,'seed':opt.seed,'theme':opt.theme,'palette':palette,
             'poster_phase':opt.poster,'bubble_y':opt.bubble_y,'start':opt.start,'span':opt.span,'demo':opt.demo,
             'inputs':{k:{'file':path.name,'sha256':digest(path)} for k,path in assets.items()},
             'inspections':records,'warnings':warnings,'local_checks_ok':True}
    (tmp/'report.json').write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf8')
    guide=['# 上传到微信红包封面开放平台','', '打开 https://cover.weixin.qq.com/ ，在有定制权限的账号中创建封面。','']
    guide+=['1. 在主封面位置选用 '+('cover.mp4。若只需静态效果，可改用 cover.jpg。' if video.exists() else 'cover.jpg。')]
    if orn.exists():guide+=['2. 封面挂件用 pendant-cover.png，气泡挂件用 pendant-bubble.png。上传气泡挂件时保留封面挂件。']
    if story.exists():guide+=[f'{len(guide)-3}. 在封面故事中上传 story.mp4。']
    guide+=['','检查头像、祝福语和開字钮是否遮住主体，再调整聊天气泡取景。核对创作材料和账号信息，由本人确认后提交。']
    guide+=['',f'模拟气泡的取景上沿位于图片高度约 {opt.bubble_y*100:g}% 处。']
    (tmp/'上传操作指南.md').write_text('\n'.join(guide)+'\n',encoding='utf8')
    return journal

def main():
    ap=argparse.ArgumentParser(description='微信红包封面本地制作，输出到新目录。')
    ap.add_argument('--doctor',action='store_true',help='检查本机，不安装依赖')
    ap.add_argument('--demo',action='store_true',help='用包内素材制作锦鲤游莲')
    ap.add_argument('--mode',choices=['auto','A','B','C','D'],default='auto')
    ap.add_argument('--scene')
    ap.add_argument('--preset',choices=['portal','theatre','bloom','koi','layers'])
    for name in ['background','hero','foreground','ornament','pendant','video','image','base','accent','gold','theme','author','prompt-file','out']:
        ap.add_argument('--'+name)
    ap.add_argument('--tool',default='zhazha-red-packet-cover v3.0.0')
    ap.add_argument('--seed',type=int,default=23)
    ap.add_argument('--story',type=float,default=0.,metavar='SECONDS')
    ap.add_argument('--motion-preview',action='store_true')
    ap.add_argument('--sender',default='创作者')
    ap.add_argument('--wish',default='恭喜发财，万事如意')
    ap.add_argument('--pendant-width',type=int,default=215)
    ap.add_argument('--poster',type=float)
    ap.add_argument('--bubble-y',type=float)
    ap.add_argument('--start',type=float,default=0.)
    ap.add_argument('--span',type=float,default=0.)
    opt=ap.parse_args()
    status=doctor()
    if opt.doctor:echo(status);return 0 if status['ready'] else 1
    if not opt.out:ap.error('请指定 --out 新目录')
    mode,preset,assets=plan(opt)
    if not status['ready'] and not opt.image:
        echo(status);raise RuntimeError('请检查本地依赖及 H.264 编码器')
    global kit, Image
    import pack_cover as kit
    from PIL import Image
    out=Path(opt.out).absolute()
    if out.exists() or out.is_symlink():raise FileExistsError('保留已有目录，请改用新目录 '+str(out))
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as scratch:
        job=Path(scratch)/'batch';job.mkdir()
        journal=run(opt,mode,preset,assets,job)
        if out.exists() or out.is_symlink():raise FileExistsError(out)
        job.rename(out)
    echo({'output':str(out),'mode':mode,'preset':preset,'files':[r['file'] for r in journal['inspections']],'warnings':journal['warnings']})
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print('制作中止：'+str(exc),file=sys.stderr)
        sys.exit(1)
