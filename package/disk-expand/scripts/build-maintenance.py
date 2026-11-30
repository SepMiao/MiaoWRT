#!/usr/bin/env python3
"""Bundle target executables and their ELF dependencies into a small initramfs."""
from pathlib import Path
import gzip
import os
import re
import shutil
import subprocess
import sys
import tempfile

root, output, init, cpio, release = map(Path, sys.argv[1:])
with tempfile.TemporaryDirectory() as folder:
    tree = Path(folder)
    copied = set()
    def copy(name):
        name = '/' + str(name).lstrip('/')
        if name in copied:
            return
        copied.add(name)
        src = root / name.lstrip('/')
        if not src.exists():
            raise RuntimeError('Missing target dependency: ' + str(src))
        dst = tree / name.lstrip('/')
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_symlink():
            target = os.readlink(src)
            dst.symlink_to(target)
            normalized = os.path.normpath(target if target.startswith('/') else str(Path(name).parent / target))
            copy(normalized)
            return
        shutil.copy2(src, dst)
        if src.read_bytes()[:4] != b'\x7fELF':
            return
        elf = subprocess.check_output(['readelf', '-d', str(src)], text=True)
        for lib in re.findall(r'\(NEEDED\).*?\[(.*?)\]', elf):
            found = next((d + lib for d in ('/lib/', '/usr/lib/') if (root / (d + lib).lstrip('/')).exists()), None)
            if found is None:
                raise RuntimeError('Unresolved library: ' + lib)
            copy(found)
        program = subprocess.check_output(['readelf', '-l', str(src)], text=True)
        for interpreter in re.findall(r'Requesting program interpreter: (.*?)\]', program):
            copy(interpreter)
    for binary in ('/bin/busybox', '/usr/sbin/e2fsck', '/usr/sbin/resize2fs', '/usr/sbin/dumpe2fs', '/usr/sbin/blkid'):
        copy(binary)
    copy('/sbin/kmodloader')
    (tree / 'sbin/insmod').symlink_to('kmodloader')
    kernel_release = release.read_text().strip()
    for module in ('nls_base', 'nls_cp437', 'nls_iso8859-1', 'fat', 'vfat'):
        path = f'/lib/modules/{kernel_release}/{module}.ko'
        if (root / path.lstrip('/')).exists():
            copy(path)
    for applet in ('sh', 'mount', 'umount', 'mkdir', 'mknod', 'cat', 'sleep', 'sync', 'reboot', 'awk', 'grep', 'tail', 'readlink'):
        p = tree / 'bin' / applet
        if not p.exists():
            p.symlink_to('busybox')
    for name in ('dev', 'proc', 'sys', 'tmp', 'boot', 'root'):
        (tree / name).mkdir(exist_ok=True)
    shutil.copy2(init, tree / 'init')
    (tree / 'init').chmod(0o755)
    names = '\0'.join(['.'] + sorted(str(p.relative_to(tree)) for p in tree.rglob('*'))) + '\0'
    archive = subprocess.check_output([str(cpio), '--null', '-o', '-H', 'newc', '--owner=0:0'],
                                      input=names.encode(), cwd=tree, stderr=subprocess.PIPE)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(gzip.compress(archive, mtime=0))
    output.with_suffix('.kernel').write_text(release.read_text().strip() + '\n')
