"""Prepare a public source checkout for local Windows x64 builds.

Create only missing art, verify the official capture wheel and rebuild the solver.
No game folder, account, screenshot, inventory or settings are consulted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path(os.environ.get("ECHO_PILOT_BUILD", r"F:\AI\tmp\echopilot2"))
WHEEL = 'windows_capture-2.0.1-cp39-abi3-win_amd64.whl'
WHEEL_SHA256 = '209c2318e2168802b9afd1005e99499639e8835e71a1e188a3ddc77c7ccc3f04'
CAPTURE_SHA256 = '9464e5a6a05e980418eeab6b3a774441b4c737ba6bd596ff0d1eead3e48bf7aa'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def restore_capture(wheel):
    dst = ROOT / 'capture/windows_capture.pyd'
    if dst.is_file() and digest(dst) == CAPTURE_SHA256:
        return
    if wheel is None:
        wheel = STAGE / 'wheels' / WHEEL
        if not wheel.is_file():
            subprocess.run([
                sys.executable, '-m', 'pip', 'download', '--disable-pip-version-check',
                '--only-binary=:all:', '--no-deps', '--dest', str(wheel.parent),
                'windows-capture==2.0.1',
            ], check=True)
    if digest(wheel) != WHEEL_SHA256:
        raise ValueError('Expected the pinned windows-capture 2.0.1 x64 wheel')
    with ZipFile(wheel) as z:
        data = z.read('windows_capture/windows_capture.pyd')
    if hashlib.sha256(data).hexdigest() != CAPTURE_SHA256:
        raise ValueError('The capture module does not match the pinned file')
    dst.parent.mkdir(exist_ok=True)
    dst.write_bytes(data)


def resources():
    roster = json.loads((ROOT / 'data/roster.json').read_text('utf-8-sig'))
    for role in roster:
        for key in ('avatar', 'maleAvatar', 'portrait', 'malePortrait'):
            if key in role:
                yield Path(role[key]).relative_to('art'), role['name']
    first = json.loads((ROOT / 'data/first.json').read_text('utf-8-sig'))
    for uid, name in first.items():
        yield Path('echoes') / (uid + '.webp'), name


def nameplate(path, name):
    """Text-only stand-in for source distributions without licensed game art."""
    portrait = path.parent.name == 'portraits'
    w, h = (540, 720) if portrait else (192, 192)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0) if portrait else '#1c2432')
    draw = ImageDraw.Draw(im)
    size = 105 if portrait else 70
    font_path = Path(os.environ['WINDIR']) / 'Fonts/msyhbd.ttc'
    label = name.replace('漂泊者·', '')[:2] if font_path.exists() else path.stem[-3:]
    if not font_path.exists():
        font_path = Path(os.environ['WINDIR']) / 'Fonts/arial.ttf'
    font = ImageFont.truetype(str(font_path), size)
    draw.text((w/2, h/2), label, fill='#dfc286', anchor='mm', font=font)
    im.save(path, format='WEBP', lossless=True)


def restore_art(directory):
    generated = copied = kept = 0
    for rel, name in resources():
        if (rel.is_absolute() or '..' in rel.parts or len(rel.parts) != 2
                or rel.parts[0] not in ('portraits','avatars','echoes')
                or not rel.stem.isdigit() or rel.suffix != '.webp'):
            raise ValueError(f'Unexpected asset path {rel}')
        dst = ROOT / 'art' / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if directory is not None and (directory / rel).is_file():
            src = directory / rel
            with Image.open(src) as im:
                if im.format != 'WEBP' or max(im.size) > 4096:
                    raise ValueError(f'Unsupported WebP {rel}')
                im.verify()
            if src.resolve() != dst.resolve():
                shutil.copyfile(src, dst)
            copied += 1
        elif dst.is_file():
            kept += 1
        else:
            nameplate(dst, name)
            generated += 1
    print(f'Art: {generated} text labels, {copied} imported, {kept} unchanged')


def build_solver(offline):
    target = Path(os.environ.setdefault('CARGO_TARGET_DIR', str(STAGE / 'cargo-target')))
    args = ['cargo','build','--release','--locked','--manifest-path',str(ROOT / 'engine/source/Cargo.toml')]
    subprocess.run(args + (['--offline'] if offline else []), check=True)
    shutil.copyfile(target / 'release/echo-solver.exe', ROOT / 'engine/echo-solver.exe')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--art-from', type=Path, help='Local art directory containing avatars, portraits, echoes')
    p.add_argument('--wheel', type=Path, help='Already downloaded windows-capture x64 wheel')
    p.add_argument('--offline', action='store_true', help='Require cached Cargo dependencies and a local wheel')
    args = p.parse_args()
    if args.art_from and not args.art_from.is_dir():
        p.error('--art-from must be an existing local art directory')
    if args.offline and not args.wheel:
        args.wheel = STAGE / 'wheels' / WHEEL
    STAGE.mkdir(parents=True, exist_ok=True)
    os.environ.update(TEMP=str(STAGE), TMP=str(STAGE), PIP_CACHE_DIR=str(STAGE / 'pip-cache'))
    os.environ.setdefault('CARGO_HOME', str(STAGE / 'cargo-home'))
    restore_capture(args.wheel)
    restore_art(args.art_from)
    build_solver(args.offline)
    print('Source checkout ready. Run tools/build-package.ps1 next.')


if __name__ == '__main__':
    main()
