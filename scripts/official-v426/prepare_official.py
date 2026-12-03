"""Prepare required official v426 metadata without changing the signed APK."""
import argparse,hashlib,json,shutil,urllib.request
from datetime import datetime,timezone
from pathlib import Path

BASE='https://github.com/maak27272/War-Wings-Updates/releases/download/v426/'
APK='War_Wings_Restoration_v426_WORLD_FLAGS_FIRMADA.apk'
APK_SHA='c01564ed1d3955a5be00fa28cbeaa6a20304c705cbff66a40165c7a9145f9234'
APK_BYTES=87732480

def prepare(output):
    output.mkdir(parents=True,exist_ok=True)
    for name in ['latest.json','validation.json']:
        with urllib.request.urlopen(BASE+name,timeout=45) as response:
            (output/name).write_bytes(response.read())
    metadata=json.loads((output/'latest.json').read_text())
    report=json.loads((output/'validation.json').read_text())
    before_data=dict(metadata['data'])
    assert metadata['format']==1 and metadata['package']=='com.tencent.warwings2'
    assert metadata['apk']['name']==APK and metadata['apk']['sha256']==APK_SHA
    assert metadata['apk']['bytes']==APK_BYTES and metadata['apk']['url']==BASE+APK
    assert report['signed_sha256']==APK_SHA and report['signature_verified']
    assert report['squadron_server_deployed']
    downloaded=output/APK
    with urllib.request.urlopen(BASE+APK,timeout=120) as response,downloaded.open('wb') as target:
        shutil.copyfileobj(response,target)
    assert downloaded.stat().st_size==APK_BYTES
    assert hashlib.sha256(downloaded.read_bytes()).hexdigest()==APK_SHA
    metadata.update(latest_version=426,minimum_version=426,mandatory=True,published=True)
    metadata['notes']='Official required v426 update: squadron ranking, member contributions (+30 win / -15 loss), squadron level progression and 250 country/territory flags. Install as an update to keep the existing account and game data.'
    assert metadata['data']==before_data
    assert len(json.dumps(metadata).encode())<65536
    # These cases follow the comparison observed in Updates389.decide:
    # mandatory && installed versionName number < minimum_version.
    decisions={}
    for installed in [423,424,425,426]:
        required=metadata['mandatory'] and installed<metadata['minimum_version']
        decisions[str(installed)]='required' if required else 'current'
        assert required==(installed<426)
    report.update(status='official_required_release',release_prerelease=False,release_is_latest=True,
                  mandatory=True,minimum_version=426,latest_version=426,apk_unchanged=True,
                  official_metadata_prepared_at=datetime.now(timezone.utc).isoformat(),
                  updater_version_source='Android PackageInfo.versionName',
                  updater_policy_cases=decisions)
    (output/'latest.json').write_text(json.dumps(metadata,indent=2)+'\n')
    (output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    (output/'RELEASE_NOTES.md').write_text('''## War Wings Project Beta — v426 official required update

**Version 426 is required.** Earlier versions must update before entering the game when the updater retrieves this release.

- Squadron rankings use accepted match contributions: **+30 per win and −15 per loss**, with an individual weekly floor of zero.
- Member contributions, squadron level progress and the corrected ranking display are included. The corresponding server update is live.
- Flag selection covers **250 countries and territories**, including Costa Rica, with profile, leaderboard, squadron, friends and HUD loading support.
- The Dominican Republic flag (`DO`) is corrected; Dominica is available as `DM`.
- The previous controller support correction is retained.

Install the APK over your existing copy; do not uninstall first. The existing v373 game-data resources are reused.

The updater feed specifies `latest_version: 426`, `minimum_version: 426`, and `mandatory: true`. Devices already running v426 are up to date.

The published APK is unchanged: its download, SHA-256 and signature have been verified. Automated build/resource checks passed; visual verification on a physical Android device or emulator remains pending.

Flag artwork source: [Flagpedia / Flagcdn](https://flagpedia.net/download/api).
''')
    print(json.dumps({'latest_version':426,'minimum_version':426,'mandatory':True,
                      'apk_sha256':APK_SHA,'apk_unchanged':True,'decisions':decisions},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=Path('promotion'))
    prepare(p.parse_args().output)
