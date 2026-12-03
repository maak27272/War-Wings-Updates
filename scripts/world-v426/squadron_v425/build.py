"""Build and verify a local squadron candidate from the signed v424 APK.

This script has no GitHub, Render, database or publication operations.
Requires Mono/mcs, Mono.Cecil 0.11, Java and Uber APK Signer 1.3 when signing.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import zipfile

SOURCE_SHA256 = 'f6b0aa8205faa0b7af5b94995b772c352d9ab67da40c9195a834039365696996'
CERT_SHA256 = '1e08a903aef9c3a721510b64ec764d01d3d094eb954161b62544ea8f187b5953'
MANAGED = 'assets/bin/Data/Managed/'
SOURCES = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def manifest_version(data, old_version='v424', new_version='v425'):
    """Change the versionName string in place; preserve package and versionCode."""
    result = bytearray(data)
    position, strings, changed = 8, None, False
    while position < len(data):
        kind, header, size = struct.unpack_from('<HHI', data, position)
        if size < header or not size:
            raise ValueError('Invalid binary XML chunk')
        if kind == 1:
            count, _, flags, start, _ = struct.unpack_from('<5I', data, position + 8)
            strings = []
            for index in range(count):
                offset = struct.unpack_from('<I', data, position + header + index * 4)[0]
                at = position + start + offset
                if flags & 0x100:
                    def length(where):
                        first = data[where]
                        return ((((first & 127) << 8) | data[where + 1]), where + 2) if first & 128 else (first, where + 1)
                    _, at = length(at)
                    length_bytes, at = length(at)
                    encoding = 'utf8'
                else:
                    units = struct.unpack_from('<H', data, at)[0]
                    at += 2
                    if units & 0x8000:
                        units = ((units & 0x7fff) << 16) | struct.unpack_from('<H', data, at)[0]
                        at += 2
                    length_bytes, encoding = units * 2, 'utf-16le'
                strings.append((data[at:at + length_bytes].decode(encoding), at, length_bytes, encoding))
        elif kind == 0x102 and strings:
            ext = position + header
            element = struct.unpack_from('<I', data, ext + 4)[0]
            if strings[element][0] == 'manifest':
                first, stride, count = struct.unpack_from('<HHH', data, ext + 8)
                for index in range(count):
                    at = ext + first + index * stride
                    name = strings[struct.unpack_from('<I', data, at + 4)[0]][0]
                    if name != 'versionName':
                        continue
                    value = strings[struct.unpack_from('<I', data, at + 16)[0]]
                    old, offset, length_bytes, encoding = value
                    if old != old_version or changed:
                        raise ValueError('Unexpected base manifest version')
                    new = new_version.encode(encoding)
                    if len(new) != length_bytes:
                        raise ValueError('Version string size changed')
                    result[offset:offset + length_bytes] = new
                    changed = True
        position += size
    if not changed:
        raise ValueError('No versionName was patched')
    return bytes(result)


def build(args):
    source = args.source.resolve()
    output = args.output.resolve()
    if sha(source.read_bytes()) != SOURCE_SHA256:
        raise ValueError('Input is not the verified signed v424 APK')
    output.mkdir(parents=True, exist_ok=True)
    managed, patched = output / 'Managed', output / 'patched'
    managed.mkdir(exist_ok=True)
    patched.mkdir(exist_ok=True)
    with zipfile.ZipFile(source) as archive:
        for name in archive.namelist():
            if name.startswith(MANAGED) and name.endswith('.dll'):
                (managed / Path(name).name).write_bytes(archive.read(name))

    mono = [str(args.mono)]
    if args.mono_config:
        mono += ['--config', str(args.mono_config.resolve())]
    env = dict(os.environ)
    # A user-space Mono installation needs its own framework before the APK's
    # legacy mscorlib, otherwise the compiler can load an incompatible corelib.
    env['MONO_PATH'] = os.pathsep.join([env.get('MONO_PATH', ''), str(args.cecil.resolve().parent), str(patched), str(managed)])

    def run(command):
        result = subprocess.run([str(part) for part in command], env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        with (output / 'build.log').open('a') as log:
            log.write(result.stdout)
        if result.returncode:
            raise RuntimeError(result.stdout)
        print(result.stdout.strip())
        return result.stdout

    def compile(name, references, extra=()):
        compiler = mono + [args.mcs] if str(args.mcs).endswith('.exe') else [str(args.mcs)]
        run(compiler + list(extra) + ['-r:' + str(path) for path in references] +
            ['-out:' + str(output / (name + '.exe')), SOURCES / (name + '.cs')])

    (output / 'build.log').write_text('Local v425 build; publication disabled.\n')
    (output / 'validation.json').unlink(missing_ok=True)
    for name in ('PatchModels', 'PatchBridge', 'VerifyPatch'):
        compile(name, [args.cecil.resolve()])
    run(mono + [output / 'PatchModels.exe', managed, patched])
    compiler = mono + [args.mcs] if str(args.mcs).endswith('.exe') else [str(args.mcs)]
    run(compiler + ['-nostdlib', '-target:library', '-r:' + str(managed / 'mscorlib.dll'),
                    '-r:' + str(patched / 'Assembly-CSharp.dll'),
                    '-out:' + str(patched / 'WarWingsSquadronDisplay.dll'), SOURCES / 'WarWingsSquadronDisplay.cs'])
    run(mono + [output / 'PatchBridge.exe', managed, patched])
    verification = run(mono + [output / 'VerifyPatch.exe', managed, patched])
    compile('TestDisplay', [patched / 'Assembly-CSharp.dll', patched / 'WarWingsSquadronDisplay.dll'])
    client_checks = run(mono + [output / 'TestDisplay.exe'])

    unsigned = output / 'War_Wings_Restoration_v425_SQUADRONS_DRAFT_unsigned.apk'
    with zipfile.ZipFile(source) as original:
        changes = {MANAGED + file.name: file.read_bytes() for file in patched.glob('*.dll')}
        if set(changes) != {MANAGED + name for name in ('Assembly-CSharp.dll', 'WarWingsTdmRecovery.dll', 'WarWingsSquadronDisplay.dll')}:
            raise ValueError('Unexpected patched assembly set')
        changes['AndroidManifest.xml'] = manifest_version(original.read('AndroidManifest.xml'))
        with zipfile.ZipFile(unsigned, 'w') as target:
            for info in original.infolist():
                if info.filename.startswith('META-INF/'):
                    continue
                target.writestr(copy.copy(info), changes.get(info.filename, original.read(info.filename)))
            for name in changes.keys() - set(original.namelist()):
                target.writestr(name, changes[name], compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(unsigned) as target:
            if target.testzip() is not None or len(target.namelist()) != len(set(target.namelist())):
                raise ValueError('Corrupt or duplicate ZIP entries')
            actual = [name for name in target.namelist() if name not in original.namelist() or target.read(name) != original.read(name)]
            if set(actual) != set(changes):
                raise ValueError('Unexpected APK entry changes')

    report = {'version': 425, 'status': 'local_draft_unpublished', 'base_version': 424,
              'source_sha256': SOURCE_SHA256, 'unsigned_sha256': sha(unsigned.read_bytes()),
              'changed_entries': actual, 'expected_certificate_sha256': CERT_SHA256,
              'gamepad_fix_preserved': True,
              'unrelated_method_bodies_verified': int(re.search(r'Verified (\d+) unchanged methods', verification)[1]),
              'managed_client_checks': int(re.search(r'Passed (\d+) managed-client checks', client_checks)[1]),
              'device_or_emulator_tested': False,
              'server_deployed': False, 'published': False}
    if args.signer:
        signed_dir = output / 'signed'
        signed = signed_dir / (unsigned.stem + '-aligned-debugSigned.apk')
        # Signer cannot combine --out with --overwrite. Replace only this build's
        # prior candidate and verify that signing preserved every APK payload.
        signed.unlink(missing_ok=True)
        command = ['java', '-jar', args.signer, '--apks', unsigned, '--out', signed_dir]
        if args.debug_keystore:
            command += ['--ksDebug', args.debug_keystore]
        run(command)
        run(['java', '-jar', args.signer, '--apks', signed, '--onlyVerify', '--verifySha256', CERT_SHA256])
        with zipfile.ZipFile(unsigned) as before, zipfile.ZipFile(signed) as after:
            if any(before.read(name) != after.read(name) for name in before.namelist()):
                raise ValueError('APK payload changed during signing')
        final = output / 'War_Wings_Restoration_v425_SQUADRONS_DRAFT_FIRMADA.apk'
        final.write_bytes(signed.read_bytes())
        report.update(signed_sha256=sha(final.read_bytes()), signed_file=final.name,
                      signed_bytes=final.stat().st_size, signing_verified=True)
    (output / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--mono', default='mono')
    parser.add_argument('--mcs', default='mcs')
    parser.add_argument('--mono-config', type=Path)
    parser.add_argument('--cecil', type=Path, required=True)
    parser.add_argument('--signer', type=Path)
    parser.add_argument('--debug-keystore', type=Path)
    build(parser.parse_args())
