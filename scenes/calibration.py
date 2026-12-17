from pathlib import Path
import json
from PIL import Image
def profile(p):
    with Image.open(p) as im:
        e=im.getexif()
        meta=e.get_ifd(34665)
        def field(k):return str(meta.get(k,e.get(k,''))).strip()
        key=[field(271),field(272),field(42036),field(37386),field(41989),field(41988),*im.size,field(274)]
        if not key[1].strip('- ') or not key[3]:key.append(p.name)
        return key
def group(paths,override=None):
    manual=json.loads(Path(override).read_text(encoding='utf-8-sig')) if override else {}
    if override and set(manual)!={p.name for p in paths}:raise ValueError('Calibration mapping must cover all filenames exactly')
    result={};keys={}
    for p in paths:
        a=profile(p)
        signature=(str(manual[p.name]),*a[6:9]) if override else tuple(a)
        gid=keys.setdefault(signature,'cam%03d'%len(keys))
        result[p.name]=dict(group=gid,profile=a,manual=bool(override))
    return result
