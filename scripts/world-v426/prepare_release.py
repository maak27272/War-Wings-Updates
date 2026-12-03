"""Prepare the v426 optional test release, rebuilding through v425 from public v424."""
import argparse,hashlib,json,os,shutil,subprocess,sys,urllib.request,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PUBLIC='https://github.com/maak27272/War-Wings-Updates/releases/download/'
V424_SHA='f6b0aa8205faa0b7af5b94995b772c352d9ab67da40c9195a834039365696996'
SIGNER_URL='https://github.com/patrickfav/uber-apk-signer/releases/download/v1.3.0/uber-apk-signer-1.3.0.jar'
SIGNER_SHA='e1299fd6fcf4da527dd53735b56127e8ea922a321128123b9c32d619bba1d835'
TEMPLATE_SHA='a1823ce4199f1a9471edc50fc559abf23f81072a442dec98bd24e8e689a86a79'
APK_NAME='War_Wings_Restoration_v426_WORLD_FLAGS_FIRMADA.apk'

def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def download(url,file,expected):
    if not file.exists():
        with urllib.request.urlopen(url,timeout=120) as response,file.open('wb') as output:shutil.copyfileobj(response,output)
    if sha(file)!=expected:raise ValueError('Input checksum mismatch: '+file.name)
    return file

def main(args):
    output=args.output.resolve();tools=output/'tools';tools.mkdir(parents=True,exist_ok=True)
    source=download(PUBLIC+'v424/War_Wings_Restoration_v424_GAMEPAD_FIRMADA.apk',tools/'base-v424.apk',V424_SHA)
    signer=download(SIGNER_URL,tools/'uber-apk-signer-1.3.0.jar',SIGNER_SHA)
    template=download(PUBLIC+'v423/latest.json',tools/'latest-v423.json',TEMPLATE_SHA)
    with zipfile.ZipFile(signer) as z:
        name=next(n for n in z.namelist() if n.endswith('debug.keystore'))
        key=tools/'debug.keystore';key.write_bytes(z.read(name))
    source_root=ROOT if (ROOT/'squadron_v425').exists() else ROOT.parent
    common=['--mono',args.mono,'--mcs',args.mcs,'--cecil',str(args.cecil.resolve()),'--signer',str(signer),'--debug-keystore',str(key)]
    if args.mono_config:common+=['--mono-config',str(args.mono_config.resolve())]
    def run(command):subprocess.run([str(x) for x in command],check=True)
    middle=output/'v425'
    run([sys.executable,source_root/'squadron_v425/build.py',source,'--output',middle]+common)
    prior=json.loads((middle/'validation.json').read_text());v425=middle/prior['signed_file']
    if prior['version']!=425 or prior['source_sha256']!=V424_SHA or not prior['signing_verified'] or sha(v425)!=prior['signed_sha256']:raise ValueError('Invalid intermediate v425')
    current=output/'v426'
    run([sys.executable,source_root/'world_flags_v426/build.py',v425,'--source-sha256',prior['signed_sha256'],'--output',current]+common)
    report=json.loads((current/'validation.json').read_text());signed=current/report['signed_file'];final=output/APK_NAME
    if not report['signature_verified'] or sha(signed)!=report['signed_sha256']:raise ValueError('Invalid final v426')
    shutil.copyfile(signed,final)
    metadata=json.loads(template.read_text());metadata.update(latest_version=426,minimum_version=423,mandatory=False)
    metadata['apk']={'name':APK_NAME,'bytes':final.stat().st_size,'sha256':sha(final),'url':PUBLIC+'v426/'+APK_NAME}
    metadata['notes']='Optional v426 test: 250 country/territory flags, 164 additions and corrected DO flag. Includes squadron ranking/contribution and level support; the corresponding server update is live. In-game verification is pending.'
    (output/'latest.json').write_text(json.dumps(metadata,indent=2)+'\n')
    (output/'SHA256SUMS.txt').write_text(sha(final)+'  '+APK_NAME+'\n')
    report.update(status='optional_prerelease_candidate',signed_file=APK_NAME,release_tag='v426',release_prerelease=True,release_is_latest=False,squadron_server_deployed=True,squadron_server_commit='e10dfd5c26644f862aedd91ed5cecdcebd3244de',build_commit=os.environ.get('GITHUB_SHA'),build_base_sha256=V424_SHA)
    (output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    (output/'RELEASE_NOTES.md').write_text('''## War Wings Project Beta — v426 test update

Adds 164 flags and expands the selector to **250 countries and territories**, including Costa Rica. Integrates the new textures into profile, leaderboard, squadron, friends and HUD asset-loading paths. Corrects the Dominican Republic flag (`DO`), with Dominica available as `DM`.

Includes the prepared squadron ranking/contribution and level display from v425. **The corresponding squadron server update is live**: +30 contribution points per win, −15 per loss with an individual weekly floor of zero, and permanent squadron level experience. Install this APK to display the new contribution and level fields correctly. The v424 controller change is preserved.

This is an **optional prerelease**, not a required update. Managed-code, resource, ZIP and signing checks pass; **in-game testing on Android or an emulator remains pending**. Please report issues in the community.

The existing v373 data resources are reused. `latest.json` is included for metadata and compatibility; this prerelease does not replace GitHub's latest stable release.

Flag artwork source: [Flagpedia / Flagcdn](https://flagpedia.net/download/api). Existing designs and special flags are retained.
''')
    print(json.dumps({'apk':APK_NAME,'sha256':sha(final),'bytes':final.stat().st_size,'checks':report['managed_checks'],'server_deployed':True},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=Path('output'));p.add_argument('--mono',default='mono');p.add_argument('--mcs',default='mcs');p.add_argument('--cecil',type=Path,required=True);p.add_argument('--mono-config',type=Path);main(p.parse_args())
