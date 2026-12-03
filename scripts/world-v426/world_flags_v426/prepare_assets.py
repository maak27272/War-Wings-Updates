"""Prepare flags from Flagpedia's PNGs and retain the game's existing flag catalog."""
from concurrent.futures import ThreadPoolExecutor
import hashlib,io,json,urllib.request
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
import pycountry

ROOT=Path(__file__).resolve().parent

def prepare(work,original):
    work.mkdir(parents=True,exist_ok=True)
    for language in ('en','es'):
        metadata=work/('countries_'+language+'.json')
        if not metadata.exists():
            metadata.write_bytes(urllib.request.urlopen('https://flagcdn.com/'+language+'/codes.json',timeout=30).read())
    names=json.loads((work/'countries_en.json').read_text())
    spanish=json.loads((work/'countries_es.json').read_text())
    codes=sorted({c.alpha_2 for c in pycountry.countries}|{'XK'})
    existing={p.stem.removeprefix('Nation_') for p in original.glob('Nation_*.png')}
    additions=sorted(set(codes)-existing)
    # The original DO image is Dominica's flag. Keep the source file, but override
    # its runtime lookup with the Dominican Republic flag; DM is added separately.
    overrides=['DO']
    raw=work/'source_flags';raw.mkdir(exist_ok=True)
    output=ROOT/'flags';output.mkdir(exist_ok=True)
    def download(code):
        file=raw/(code+'.png')
        if not file.exists():
            for attempt in range(3):
                try:
                    request=urllib.request.Request('https://flagcdn.com/w320/'+code.lower()+'.png',headers={'User-Agent':'WarWingsProjectBeta-asset-preparation/1.0'})
                    data=urllib.request.urlopen(request,timeout=30).read()
                    image=Image.open(io.BytesIO(data));image.verify()
                    file.write_bytes(data);break
                except Exception:
                    if attempt==2:raise
        return code
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(download, additions+overrides))
    cloth=np.asarray(Image.open(original/'Nation_FR.png').convert('RGB'),dtype=np.float32).max(axis=2)/255.0
    # Retain the original small cloth grain without repainting official designs.
    cloth=np.clip(0.72+cloth*0.28,0.77,1.0)
    records=[]
    for code in codes:
        row={'code':code,'name_en':names[code.lower()],'name_es':spanish.get(code.lower(),names[code.lower()])}
        if code in additions+overrides:
            source=Image.open(raw/(code+'.png')).convert('RGBA')
            scaled=ImageOps.contain(source,(122,77),Image.Resampling.LANCZOS)
            canvas=Image.new('RGBA',(122,77),(0,0,0,0));canvas.alpha_composite(scaled,((122-scaled.width)//2,(77-scaled.height)//2))
            pixels=np.array(canvas);pixels[:,:,:3]=np.rint(pixels[:,:,:3].astype(np.float32)*cloth[:,:,None]).astype(np.uint8)
            target=output/('Nation_'+code+'.png');Image.fromarray(pixels).save(target,optimize=True)
            row.update(source='https://flagcdn.com/w320/'+code.lower()+'.png',source_sha256=hashlib.sha256((raw/(code+'.png')).read_bytes()).hexdigest(),resource='world.flag.'+code.lower(),sha256=hashlib.sha256(target.read_bytes()).hexdigest(),kind='corrected_original' if code in overrides else 'added')
        else:row.update(kind='original_unchanged',resource='ui.profileflag.'+code.lower())
        records.append(row)
    result={'schema':426,'catalog':'ISO 3166-1 alpha-2 plus XK','country_and_territory_count':len(codes),'added_count':len(additions),'corrected_codes':overrides,'retained_original_codes':sorted(existing),'source':'https://flagpedia.net/download/api','prepared_on':'2026-12-03','flags':records}
    (ROOT/'catalog.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    (ROOT/'codes.txt').write_text('\n'.join(codes)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('flags','retained_original_codes')},ensure_ascii=False,indent=2))

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--work',type=Path,required=True);parser.add_argument('--original',type=Path,required=True)
    args=parser.parse_args();prepare(args.work,args.original)
