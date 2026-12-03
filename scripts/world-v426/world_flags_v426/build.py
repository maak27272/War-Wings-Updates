"""Build a local v426 flags draft; no remote writes or deployment commands."""
import argparse,copy,hashlib,importlib.util,json,os,re,subprocess,zipfile
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parent
MANAGED='assets/bin/Data/Managed/'
SOURCE_SHA256='d9ac1d23adbabc27c3624afba71e9d2bb23a3fc4613c2bcd82a9f23b11ccb999'
CERT_SHA256='1e08a903aef9c3a721510b64ec764d01d3d094eb954161b62544ea8f187b5953'
spec=importlib.util.spec_from_file_location('squadron_build',ROOT.parent/'squadron_v425/build.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
sha=lambda data:hashlib.sha256(data).hexdigest()

def build(args):
    source=args.source.resolve();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    expected_source=args.source_sha256 or SOURCE_SHA256
    if not re.fullmatch('[0-9a-f]{64}',expected_source):raise ValueError('Invalid base SHA-256')
    if sha(source.read_bytes())!=expected_source:raise ValueError('Expected the verified v425 input')
    catalog=json.loads((ROOT/'catalog.json').read_text());codes=(ROOT/'codes.txt').read_text().splitlines()
    if len(codes)!=250 or len(set(codes))!=250:raise ValueError('Incomplete catalog')
    flags={r['code']:r for r in catalog['flags']};embedded=[r for r in flags.values() if r['kind']!='original_unchanged']
    for r in embedded:
        file=ROOT/'flags'/('Nation_'+r['code']+'.png')
        if sha(file.read_bytes())!=r['sha256']:raise ValueError('Asset hash mismatch: '+r['code'])
        with Image.open(file) as image:
            image.load()
            if image.size!=(122,77) or image.mode!='RGBA':raise ValueError('Invalid flag format: '+r['code'])
    managed=out/'Managed';patched=out/'patched';managed.mkdir(exist_ok=True);patched.mkdir(exist_ok=True)
    with zipfile.ZipFile(source) as z:
        for n in z.namelist():
            if n.startswith(MANAGED) and n.endswith('.dll'):(managed/Path(n).name).write_bytes(z.read(n))
        manifest=json.loads(z.read('assets/recovery/data-manifest-v373.json'))
        for r in flags.values():
            if r['kind']=='original_unchanged' and r['resource'] not in manifest['resources']:raise ValueError('Original fallback missing: '+r['code'])
    mono=[str(args.mono)]
    if args.mono_config:mono+=['--config',str(args.mono_config.resolve())]
    env=dict(os.environ);env['MONO_PATH']=os.pathsep.join([env.get('MONO_PATH',''),str(args.cecil.resolve().parent),str(patched),str(managed)])
    (out/'build.log').write_text('Local world-flags build; no publishing.\n');(out/'validation.json').unlink(missing_ok=True)
    def run(command):
        r=subprocess.run([str(x) for x in command],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        with (out/'build.log').open('a') as f:f.write(r.stdout)
        if r.returncode:raise RuntimeError(r.stdout)
        print(r.stdout.strip(),flush=True);return r.stdout
    compiler=mono+[str(args.mcs)] if str(args.mcs).endswith('.exe') else [str(args.mcs)]
    for name in ['PatchWorldFlags','VerifyWorldFlags']:
        run(compiler+['-r:'+str(args.cecil.resolve()),'-out:'+str(out/(name+'.exe')),ROOT/(name+'.cs')])
    tsv=out/'catalog.tsv';tsv.write_text(''.join(r['code']+'\t'+r['name_en']+'\t'+r['name_es']+'\n' for r in catalog['flags']))
    command=compiler+['-nostdlib','-target:library','-r:'+str(managed/'mscorlib.dll'),'-r:'+str(managed/'System.dll'),'-r:'+str(managed/'UnityEngine.dll'),'-out:'+str(patched/'WarWingsWorldFlags.dll'),'-resource:'+str(tsv)+',world.catalog']
    command+=['-resource:'+str(ROOT/'flags'/('Nation_'+r['code']+'.png'))+','+r['resource'] for r in embedded]
    run(command+[ROOT/'WorldFlags.cs'])
    run(mono+[out/'PatchWorldFlags.exe',managed,patched,ROOT/'codes.txt'])
    unchanged=run(mono+[out/'VerifyWorldFlags.exe',managed,patched])
    run(compiler+['-r:'+str(patched/'WarWingsWorldFlags.dll'),'-r:'+str(managed/'UnityEngine.dll'),'-out:'+str(out/'TestWorldFlags.exe'),ROOT/'TestWorldFlags.cs'])
    checks=run(mono+[out/'TestWorldFlags.exe',ROOT/'codes.txt'])
    unsigned=out/'War_Wings_Restoration_v426_WORLD_FLAGS_DRAFT_unsigned.apk'
    with zipfile.ZipFile(source) as original:
        changes={MANAGED+n:(patched/n).read_bytes() for n in ['WarWingsTdmRecovery.dll','WarWingsLocalHangar.dll','Assembly-CSharp.dll','WarWingsWorldFlags.dll']}
        changes['AndroidManifest.xml']=base.manifest_version(original.read('AndroidManifest.xml'),'v425','v426')
        with zipfile.ZipFile(unsigned,'w') as target:
            for info in original.infolist():
                if info.filename.startswith('META-INF/'):continue
                target.writestr(copy.copy(info),changes.get(info.filename,original.read(info.filename)))
            for n in changes.keys()-set(original.namelist()):target.writestr(n,changes[n],compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(unsigned) as z:
            if z.testzip() or len(z.namelist())!=len(set(z.namelist())):raise ValueError('Invalid APK ZIP')
            changed=[n for n in z.namelist() if n not in original.namelist() or z.read(n)!=original.read(n)]
            if set(changed)!=set(changes):raise ValueError('Unexpected APK content change')
    report={'version':426,'status':'unpublished_local_draft','base_version':425,'source_sha256':expected_source,'codes':250,'added_flags':catalog['added_count'],'corrected_codes':catalog['corrected_codes'],'embedded_flags':len(embedded),'flag_dimensions':[122,77],'managed_checks':int(re.search(r'Passed (\d+) managed world-flag checks',checks)[1]),'unchanged_method_bodies':int(re.search(r'Verified (\d+) unchanged methods',unchanged)[1]),'changed_entries':changed,'unsigned_sha256':sha(unsigned.read_bytes()),'backend_changes_required_for_flags':False,'gamepad_and_squadron_draft_preserved':True,'published':False,'deployed':False,'device_or_emulator_tested':False}
    if args.signer:
        signed=out/'signed'/(unsigned.stem+'-aligned-debugSigned.apk');signed.unlink(missing_ok=True)
        cmd=['java','-jar',args.signer,'--apks',unsigned,'--out',signed.parent]
        if args.debug_keystore:cmd+=['--ksDebug',args.debug_keystore]
        run(cmd);run(['java','-jar',args.signer,'--apks',signed,'--onlyVerify','--verifySha256',CERT_SHA256])
        with zipfile.ZipFile(unsigned) as before,zipfile.ZipFile(signed) as after:
            if any(before.read(n)!=after.read(n) for n in before.namelist()):raise ValueError('Signing changed APK payload')
        final=out/'War_Wings_Restoration_v426_WORLD_FLAGS_DRAFT_FIRMADA.apk';final.write_bytes(signed.read_bytes())
        report.update(signed_file=final.name,signed_sha256=sha(final.read_bytes()),signed_bytes=final.stat().st_size,signature_verified=True)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--source-sha256');p.add_argument('--output',type=Path,required=True);p.add_argument('--mono',default='mono');p.add_argument('--mcs',default='mcs');p.add_argument('--mono-config',type=Path);p.add_argument('--cecil',type=Path,required=True);p.add_argument('--signer',type=Path);p.add_argument('--debug-keystore',type=Path);build(p.parse_args())
