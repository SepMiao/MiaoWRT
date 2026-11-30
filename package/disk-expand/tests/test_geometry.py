#!/usr/bin/env python3
"""Check the production geometry parser against real disposable partition tables."""
import pathlib
import re
import subprocess
import tempfile

source = (pathlib.Path(__file__).parents[1] / 'files/usr/libexec/miaowrt-disk-expand').read_text()
geometry = re.search(r'geometry=\$\(printf.*?awk -F: -v n="\$number" \'(.*?)\'\)', source).group(1)
target = re.search(r'target=\$\(printf.*?awk -F: -v end="\$end" \'(.*?)\'\)', source).group(1)

def awk(program, table, **variables):
    args = ['awk', '-F:']
    for name, value in variables.items():
        args += ['-v', f'{name}={value}']
    return subprocess.check_output(args + [program], input=table, text=True).strip()

def parted(image, *args):
    return subprocess.check_output(['parted', '-m', '-s', str(image), 'unit', 's', *args], text=True)

with tempfile.TemporaryDirectory() as directory:
    for label in ('gpt', 'msdos'):
        image = pathlib.Path(directory) / (label + '.img')
        with image.open('wb') as stream:
            stream.truncate(64 * 1024 * 1024)
        parted(image, 'mktable', label, 'mkpart', 'primary', 'ext4', '2048s', '32767s')
        table = parted(image, 'print', 'free')
        start, end = awk(geometry, table, n=1).split()
        assert (start, end) == ('2048', '32767'), table
        goal = awk(target, table, end=end)
        assert int(goal) > int(end)
        parted(image, 'resizepart', '1', goal + 's')
        table = parted(image, 'print', 'free')
        assert awk(geometry, table, n=1).split() == [start, goal]
        assert not awk(target, table, end=goal)
        # An existing following partition must never be included.
        parted(image, 'rm', '1', 'mkpart', 'primary', 'ext4', '2048s', '32767s',
               'mkpart', 'primary', 'ext4', '65536s', '98303s')
        table = parted(image, 'print', 'free')
        goal = awk(target, table, end=32767)
        assert int(goal) < 65536, table
        assert awk(geometry, table, n=2).split() == ['65536', '98303']
        print(label + ': growth, full capacity, and following-partition boundary passed')
