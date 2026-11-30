#!/usr/bin/env python3
"""Regression check: packaging must not localize GRUB module exports.
Run against the package's final ipkg staging directory after compilation.
"""
from pathlib import Path
import subprocess
import sys

root = Path(sys.argv[1])
for platform in ('pc', 'efi'):
    folder = root / ('usr/share/miaowrt/grub-' + platform)
    if not folder.exists():
        assert platform == 'efi', 'Missing BIOS modules'
        continue
    module = folder / 'disk.mod'
    output = subprocess.check_output(['nm', '-g', '--defined-only', str(module)], text=True)
    assert any(line.split()[-2:] == ['T', 'grub_disk_write'] for line in output.splitlines()), output
    for name in ('loadenv', 'disk', 'extcmd'):
        sections = subprocess.check_output(['readelf', '-S', str(module.with_name(name + '.mod'))], text=True)
        assert '.symtab' in sections, name
    print(platform + ': GRUB symbol tables and grub_disk_write export preserved')
