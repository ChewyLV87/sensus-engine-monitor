"""Generate Engine Monitor artwork from its approved concept and the previous assets.
Usage: python smooth_generate.py <reference.png> <old assets directory> <output dir>
Requires Pillow and NumPy. Output PNGs are committed; no Python dependencies for app builds.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

source, old, output = map(Path, sys.argv[1:])
output.mkdir(parents=True, exist_ok=True)
ref = Image.open(source).convert("RGB")
if ref.size != (1536, 1024):
    raise ValueError("Expected the approved 1536x1024 three-theme reference")
palette = {
    "red": ((255, 57, 72), (144, 33, 42)),
    "gold": ((255, 185, 73), (147, 100, 34)),
    "silver": ((211, 231, 244), (95, 119, 134)),
    "blue": ((73, 168, 255), (40, 90, 140)),
}
def save(im, name):
    im.save(output / (name + ".png"), optimize=True)

# The neutral chrome ring is a real crop of the silver dial in the
# approved reference, feathered radially to remove every baked-in digit,
# tick and coloured arc. The black dial face is generated separately.
n=360
y,x=np.mgrid[0:n,0:n]
r=np.hypot(x-(n-1)/2,y-(n-1)/2)/(n/2)
crop=ref.crop((1045,105,1280,340)).resize((n,n),Image.Resampling.LANCZOS)
rim=np.asarray(crop,dtype=np.float32)
face=12+9*np.maximum(0,1-r) + 10*np.exp(-((y/n-.18)/.3)**2)
face=np.repeat(face[:,:,None],3,axis=2)
mix=np.clip((r-.855)/.04,0,1)[:,:,None]
rgb=face*(1-mix)+rim*mix
# Only outer metallic bezel survives; outside is transparent.
alpha=np.clip((.995-r)/.019,0,1)*255
save(Image.fromarray(np.dstack((rgb,alpha)).clip(0,255).astype('uint8'),'RGBA'),'chrome-dial')

# Crop genuine reference pictograms without neighbouring text. Use
# red chroma as alpha, leaving a neutral mask for Slint's theme colorize.
boxes={
 "coolant": (40,462,83,507),
 "oil": (275,463,326,506),
 "dpf": (35,543,90,579),
 "drop": (282,541,317,585),
 "adblue": (44,619,85,668),
 "fuel": (281,617,325,668),
}
for name,box in boxes.items():
    a=np.asarray(ref.crop(box),dtype=np.float32)
    red=np.maximum(0,a[:,:,0]-np.maximum(a[:,:,1],a[:,:,2]))
    alpha=np.clip((red-18)*255/145,0,255).astype('uint8')
    mask=Image.fromarray(alpha,'L')
    bbox=mask.getbbox()
    if not bbox:
        raise ValueError(name)
    mask=mask.crop(bbox)
    mask.thumbnail((88,88),Image.Resampling.LANCZOS)
    # Upscale to a uniform optical size. Source edges already anti-aliased.
    factor=82/max(mask.size)
    mask=mask.resize(tuple(max(1,round(v*factor)) for v in mask.size),Image.Resampling.LANCZOS)
    icon=Image.new('RGBA',(100,100),(255,255,255,0))
    icon.paste((255,255,255,255),((100-mask.width)//2,(100-mask.height)//2),mask)
    # paste to transparent white may premultiply RGB; set pure neutral mask.
    icon=Image.merge('RGBA',(*(Image.new('L',(100,100),255) for _ in range(3)),icon.getchannel('A')))
    save(icon,'icon-'+name)
for f in old.glob('icon-*.png'):
    if f.stem[5:] not in boxes:
        im=Image.open(f).convert('RGBA')
        mask=im.getchannel('A').resize((100,100),Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(.35))
        save(Image.merge('RGBA',(*(Image.new('L',(100,100),255) for _ in range(3)),mask)),f.stem)

# Large low-frequency texture only: keep the original theme, suppress
# high-frequency grain and do not render any baked-in labels.
for theme in palette:
    bg=Image.open(old/f'background-{theme}.png').convert('RGB').filter(ImageFilter.GaussianBlur(1.05))
    bg=bg.resize((500,575),Image.Resampling.LANCZOS)
    save(bg,'background-'+theme)

def frame(kind, theme, w, h):
    # Anti-aliased geometric edge at 2x output resolution. Separate
    # native-sized variants avoid stretching thumbnail raster outlines.
    S=2; W=w*S; H=h*S
    accent,mid=palette[theme]
    yy=np.linspace(0,1,H)[:,None,None]
    xx=np.linspace(0,1,W)[None,:,None]
    top=np.array([40,41,43]); base=np.array([13,14,15])
    shade=base+(top-base)*np.exp(-yy*8)
    shade=shade+np.array([6,6,6])*np.exp(-((yy-.91)/.16)**2)
    if kind=='nav-on':
        tint=(.04+.46*yy**2)*np.array(mid)
    else:
        tint=(.015+.10*yy**4)*np.array(mid)
    pixels=np.broadcast_to(shade+tint,(H,W,3)).copy()
    # Restrained accent reflection along the lower edge.
    pixels+=np.array(accent)*(.055 if kind!='nav-on' else .17)*np.exp(-((yy-.96)/.065)**2)*np.exp(-((xx-.5)/.43)**2)
    img=Image.fromarray(pixels.clip(0,255).astype('uint8'),'RGB').convert('RGBA')
    mask=Image.new('L',(W,H))
    m=ImageDraw.Draw(mask)
    d=ImageDraw.Draw(img)
    inset=2*S
    if kind=='card':
        m.rounded_rectangle((inset,inset,W-1-inset,H-1-inset),radius=10*S,fill=255)
        d.rounded_rectangle((inset,inset,W-1-inset,H-1-inset),radius=10*S,outline=(101,105,108),width=2*S)
        d.line([(12*S,H-3*S),(W-12*S,H-3*S)],fill=mid,width=S)
    else:
        c=min(24,h//3)*S
        pts=[(inset+c,inset),(W-inset-c//2,inset),(W-1-inset,inset+c//2),
             (W-1-inset,H-1-inset-c),(W-1-inset-c,H-1-inset),(inset+c//2,H-1-inset),
             (inset,H-1-inset-c//2),(inset,inset+c)]
        m.polygon(pts,fill=255)
        d.line(pts+[pts[0]],fill=accent if kind=='nav-on' else (110,114,118),width=2*S,joint='curve')
        d.line([pts[4],pts[5],pts[6]],fill=accent if kind=='nav-on' else mid,width=2*S)
        d.line([pts[7],pts[0],pts[1]],fill=(186,190,192) if kind!='nav-on' else accent,width=S)
    img.putalpha(mask)
    return img.resize((w,h),Image.Resampling.LANCZOS)
for theme in palette:
    for kind,w,h in [('card',370,94),('wide',740,86),('header',740,62),('nav-on',254,76),('nav-off',254,76)]:
        save(frame(kind,theme,w,h),kind+'-'+theme)
assert len(list(output.glob('*.png')))==len(list(old.glob('*.png')))
