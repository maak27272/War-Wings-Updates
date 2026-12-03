"""Prepare the signed controller candidate and its release metadata."""
import argparse
import hashlib
import json
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path

from build_gamepad import build, CERT_SHA256

BASE = 'https://github.com/maak27272/War-Wings-Updates/releases/download/v423/'
SIGNER_URL = 'https://github.com/patrickfav/uber-apk-signer/releases/download/v1.3.0/uber-apk-signer-1.3.0.jar'
SIGNER_SHA256 = 'e1299fd6fcf4da527dd53735b56127e8ea922a321128123b9c32d619bba1d835'
NAME = 'War_Wings_Restoration_v424_GAMEPAD_FIRMADA.apk'


def download(url, target, expected=None):
    target = Path(target)
    if not target.exists():
        with urllib.request.urlopen(url, timeout=120) as response:
            with target.open('wb') as stream:
                shutil.copyfileobj(response, stream)
    if expected and hashlib.sha256(target.read_bytes()).hexdigest() != expected:
        raise ValueError('Download checksum mismatch: ' + target.name)
    return target


def prepare(source=None, output=Path('output')):
    output = Path(output).resolve()
    tools = output / 'tools'
    tools.mkdir(parents=True, exist_ok=True)
    source = Path(source) if source else download(BASE + 'War_Wings_Restoration_v423_TDM_FIRMADA.apk', tools / 'base-v423.apk')
    unsigned = build(source, output)
    jar = download(SIGNER_URL, tools / 'uber-apk-signer-1.3.0.jar', SIGNER_SHA256)
    with zipfile.ZipFile(jar) as archive:
        entry = next(n for n in archive.namelist() if n.endswith('debug.keystore'))
        key = tools / 'debug.keystore'
        key.write_bytes(archive.read(entry))
    signed_dir = output / 'signed'
    subprocess.run(['java', '-jar', str(jar), '--apks', str(unsigned),
                    '--ksDebug', str(key), '--out', str(signed_dir)], check=True)
    candidates = list(signed_dir.glob('*.apk'))
    if len(candidates) != 1:
        raise ValueError('Expected exactly one signed APK')
    apk = output / NAME
    shutil.copyfile(candidates[0], apk)
    subprocess.run(['java', '-jar', str(jar), '--apks', str(apk),
                    '--onlyVerify', '--verifySha256', CERT_SHA256], check=True)
    sha = hashlib.sha256(apk.read_bytes()).hexdigest()
    template = download(BASE + 'latest.json', tools / 'latest-v423.json',
                        'a1823ce4199f1a9471edc50fc559abf23f81072a442dec98bd24e8e689a86a79')
    metadata = json.loads(template.read_text())
    metadata.update(latest_version=424, minimum_version=423, mandatory=False)
    metadata['apk'] = {'name': NAME, 'bytes': apk.stat().st_size, 'sha256': sha,
                       'url': 'https://github.com/maak27272/War-Wings-Updates/releases/download/v424/' + NAME}
    metadata['notes'] = ('Gamepad test candidate: enables the existing standard Android controller input '
                         'at startup and in the local configuration. Physical controller testing is pending. '
                         'Existing v373 resources are reused.')
    (output / 'latest.json').write_text(json.dumps(metadata, indent=2) + '\n')
    (output / 'SHA256SUMS.txt').write_text(sha + '  ' + NAME + '\n')
    report_path = output / 'validation.json'
    report = json.loads(report_path.read_text())
    report.update(signed_sha256=sha, signed_bytes=apk.stat().st_size,
                  signing_certificate_matches_v423=True, apk_signature_and_alignment_verified=True)
    report_path.write_text(json.dumps(report, indent=2) + '\n')
    (output / 'RELEASE_NOTES.md').write_text('''Gamepad test candidate v424

- Enables standard Android gamepad support when no internal preference exists.
- Enables controller input in the embedded local startup configuration.
- Preserves the existing button/axis mappings and v373 resources.
- Signed with the same certificate as v423; can install as an update.

Validation: managed configuration, CIL defaults, APK entry isolation, signature
and alignment verified. Physical Bluetooth controller testing is pending.

This is an optional prerelease. The current stable updater remains on v423.
''')
    print(json.dumps({'apk': str(apk), 'sha256': sha, 'certificate_matches': True}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path)
    p.add_argument('--output', type=Path, default=Path('output'))
    args = p.parse_args()
    prepare(args.source, args.output)
