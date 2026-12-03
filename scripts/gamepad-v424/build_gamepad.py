"""Build the v424 controller-enablement candidate from the verified v423 APK.

Only the embedded gamepad flag, its startup default and Android version name
change. This does not claim hardware verification or universal controller maps.
"""
import argparse
import copy
import hashlib
import json
import struct
import zipfile
from pathlib import Path

import dnfile
from dncil.cil.body import CilMethodBody
from dncil.cil.body.reader import CilMethodBodyReaderBytes

SOURCE_SHA256 = 'b73e4bfe52c8de37473218a6d88eaed0f7f9d77a67650910f9e191efb111a128'
CERT_SHA256 = '1e08a903aef9c3a721510b64ec764d01d3d094eb954161b62544ea8f187b5953'
MANAGED = 'assets/bin/Data/Managed/'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def resource(pe, name):
    return next(r.data for r in pe.net.resources if str(r.name) == name)


def config_values(data):
    return dict(line.split('=', 1) for line in data.decode('utf8').splitlines()
                if '=' in line and not line.lstrip().startswith((';', '#')))


def patch_config(data):
    pe = dnfile.dnPE(data=data)
    before = resource(pe, 'offline-config')
    first = before.splitlines(keepends=True)[0]
    if not first.startswith(b';') or len(first) < 25:
        raise ValueError('Unexpected config comment layout')
    enabled = b'enable_gamepad_input=1\n'
    replacement = enabled + b';' + b' ' * (len(first) - len(enabled) - 2) + b'\n'
    after = replacement + before[len(first):]
    if len(after) != len(before) or data.count(before) != 1:
        raise ValueError('Unexpected managed resource layout')
    expected = config_values(before)
    expected['enable_gamepad_input'] = '1'
    if config_values(after) != expected:
        raise ValueError('Unexpected configuration change')
    patched = data.replace(before, after, 1)
    check = dnfile.dnPE(data=patched)
    if resource(check, 'medium-index') != resource(pe, 'medium-index'):
        raise ValueError('Resource index changed')
    return patched


def token_name(pe, token):
    value = token.value
    if value >> 24 == 0x70:
        return pe.net.user_strings.get(value & 0xffffff).value
    row = pe.net.mdtables.tables[value >> 24].rows[(value & 0xffffff) - 1]
    return str(getattr(row, 'Name', ''))


def startup_default_offsets(data):
    pe = dnfile.dnPE(data=data)
    matches = []
    for t in pe.net.mdtables.TypeDef:
        if not str(t.TypeName).startswith('<Initialize_Co>'):
            continue
        for mi in t.MethodList:
            method = mi.row
            if str(method.Name) != 'MoveNext' or not method.Rva:
                continue
            body = CilMethodBody(CilMethodBodyReaderBytes(pe.get_data(method.Rva)))
            ins = body.instructions
            if not any(i.opcode.name == 'ldstr' and
                       token_name(pe, i.operand) == 'AllowUIGamePadInput' for i in ins):
                continue
            for j, instruction in enumerate(ins):
                if (instruction.opcode.name in ('call', 'callvirt') and
                    token_name(pe, instruction.operand) == 'set_AllowUIGamePadInput'):
                    prev = ins[j - 1]
                    if prev.opcode.name not in ('ldc.i4.0', 'ldc.i4.1'):
                        raise ValueError('Unexpected startup switch layout')
                    matches.append((pe.get_offset_from_rva(method.Rva) + prev.offset,
                                    prev.opcode.name))
    if len(matches) != 2:
        raise ValueError('Expected exactly two startup gamepad switch assignments')
    return matches


def patch_startup(data):
    assignments = startup_default_offsets(data)
    if [name for _, name in assignments] != ['ldc.i4.1', 'ldc.i4.0']:
        raise ValueError('Unexpected gamepad startup defaults')
    offset = assignments[1][0]
    if data[offset] != 0x16:
        raise ValueError('Unexpected CIL opcode')
    result = bytearray(data)
    result[offset] = 0x17  # ldc.i4.1: absent preference enables support too.
    after = bytes(result)
    if [name for _, name in startup_default_offsets(after)] != ['ldc.i4.1', 'ldc.i4.1']:
        raise ValueError('Startup default patch did not validate')
    return after


def strings_with_offsets(data, pos, header_size):
    count, _, flags, start, _ = struct.unpack_from('<5I', data, pos + 8)
    values = []
    for i in range(count):
        offset = struct.unpack_from('<I', data, pos + header_size + i * 4)[0]
        at = pos + start + offset
        if flags & 0x100:
            def length(p):
                first = data[p]
                return (((first & 0x7f) << 8) | data[p + 1], p + 2) if first & 0x80 else (first, p + 1)
            _, at = length(at)
            size, at = length(at)
            encoding = 'utf8'
        else:
            size = struct.unpack_from('<H', data, at)[0]
            at += 2
            if size & 0x8000:
                size = ((size & 0x7fff) << 16) | struct.unpack_from('<H', data, at)[0]
                at += 2
            size *= 2
            encoding = 'utf-16le'
        values.append((data[at:at + size].decode(encoding), at, size, encoding))
    return values


def patch_manifest(data):
    result = bytearray(data)
    pos, strings, changed = 8, None, False
    while pos < len(data):
        typ, header, size = struct.unpack_from('<HHI', data, pos)
        if size < header or size == 0:
            raise ValueError('Invalid Android XML chunk')
        if typ == 1:
            strings = strings_with_offsets(data, pos, header)
        elif typ == 0x102 and strings:
            ext = pos + header
            element = struct.unpack_from('<I', data, ext + 4)[0]
            if strings[element][0] == 'manifest':
                attr_start, attr_size, count = struct.unpack_from('<HHH', data, ext + 8)
                for i in range(count):
                    at = ext + attr_start + i * attr_size
                    name = strings[struct.unpack_from('<I', data, at + 4)[0]][0]
                    if name == 'versionName':
                        index = struct.unpack_from('<I', data, at + 16)[0]
                        old, offset, length, encoding = strings[index]
                        if old != 'v423' or changed:
                            raise ValueError('Unexpected APK version name')
                        value = 'v424'.encode(encoding)
                        if len(value) != length:
                            raise ValueError('Version name length changed')
                        result[offset:offset + length] = value
                        changed = True
        pos += size
    if not changed:
        raise ValueError('Android version name was not found')
    return bytes(result)


def build(source, output):
    source, output = Path(source), Path(output)
    if digest(source.read_bytes()) != SOURCE_SHA256:
        raise ValueError('Input is not the verified v423 release; refusing to patch')
    output.mkdir(parents=True, exist_ok=True)
    unsigned = output / 'War_Wings_Restoration_v424_GAMEPAD_unsigned.apk'
    with zipfile.ZipFile(source) as original:
        changes = {
            MANAGED + 'WarWingsGateServer.dll': patch_config(original.read(MANAGED + 'WarWingsGateServer.dll')),
            MANAGED + 'Assembly-CSharp.dll': patch_startup(original.read(MANAGED + 'Assembly-CSharp.dll')),
            'AndroidManifest.xml': patch_manifest(original.read('AndroidManifest.xml')),
        }
        with zipfile.ZipFile(unsigned, 'w') as target:
            for info in original.infolist():
                if info.filename.startswith('META-INF/'):
                    continue
                target.writestr(copy.copy(info), changes.get(info.filename, original.read(info.filename)))
        with zipfile.ZipFile(unsigned) as target:
            if target.testzip() is not None or len(target.namelist()) != len(set(target.namelist())):
                raise ValueError('Invalid output ZIP')
            actual = [n for n in target.namelist() if target.read(n) != original.read(n)]
            if set(actual) != set(changes):
                raise ValueError('Unexpected APK entry changes')
    report = {'base_version': 423, 'version': 424, 'source_sha256': SOURCE_SHA256,
              'unsigned_sha256': digest(unsigned.read_bytes()), 'changed_entries': actual,
              'startup_gamepad_defaults': [True, True], 'embedded_enable_gamepad_input': 1,
              'package_and_version_code_preserved': True, 'physical_controller_tested': False,
              'mapping_changes': False, 'expected_signing_certificate_sha256': CERT_SHA256}
    (output / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return unsigned


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--output', type=Path, default=Path('output'))
    args = parser.parse_args()
    build(args.source, args.output)
