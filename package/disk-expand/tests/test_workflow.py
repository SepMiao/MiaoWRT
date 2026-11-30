#!/usr/bin/env python3
"""Run the shell workflow in a temporary fake /proc, /sys and device-tool environment.
No host block device is opened; partition and resize calls are simulated.
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).parents[1] / 'files/usr/libexec/miaowrt-disk-expand'

class Workflow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for path in ('bin', 'etc', 'tmp', 'proc/self', 'sys/dev/block',
                     'sys/devices/block/sda/sda2', 'sys/class/block/sda/queue'):
            (self.root / path).mkdir(parents=True, exist_ok=True)
        self.state = dict(end=32767, target=131071, blocks=3840, resize='success', reread=True)
        (self.root / 'proc/self/mountinfo').write_text('1 0 8:2 / / rw - ext4 /dev/sda2 rw\n')
        (self.root / 'proc/mounts').write_text('/dev/sda2 / ext4 rw 0 0\n')
        self.sys = self.root / 'sys/devices/block/sda/sda2'
        (self.sys / 'partition').write_text('2')
        (self.sys / 'start').write_text('2048')
        (self.sys / 'size').write_text('30720')
        (self.root / 'sys/dev/block/8:2').symlink_to(self.sys)
        (self.root / 'sys/class/block/sda/queue/logical_block_size').write_text('512')
        self.tool = self.root / 'bin/tool'
        self.tool.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
r=Path(os.environ['FIXTURE'])
p=r/'state.json'
s=json.loads(p.read_text())
name=Path(sys.argv[0]).name
with (r/'calls').open('a') as f:f.write(name+' '+' '.join(sys.argv[1:])+'\\n')
if name=='parted':
 if 'resizepart' in sys.argv:
  s['end']=int(sys.argv[-1].rstrip('s'))
  if s['reread']:(r/'sys/devices/block/sda/sda2/size').write_text(str(s['end']-2048+1))
 else:
  print('BYT;\\n/dev/sda:200000s:scsi:512:512:gpt::;')
  print(f"2:2048s:{s['end']}s:{s['end']-2048+1}s:ext4::;")
  if s['end']<s['target']:print(f"1:{s['end']+1}s:{s['target']}s:{s['target']-s['end']}s:free;")
elif name=='dumpe2fs':print(f"Block count: {s['blocks']}\\nBlock size: 4096")
elif name=='resize2fs':
 if s['resize']=='success':s['blocks']=(s['end']-2048+1)*512//4096
 elif s['resize']=='partial':
  s['blocks']+=1024
  p.write_text(json.dumps(s));sys.exit(1)
elif name=='df':print('Filesystem 1024-blocks Used Available Capacity Mounted on\\n/dev/sda2 10000 1000 9000 10% /')
elif name=='dmesg':print('EXT4-fs: reserved block 32 not at offset 31')
p.write_text(json.dumps(s))
''')
        self.tool.chmod(0o755)
        for name in ('parted', 'partprobe', 'dumpe2fs', 'resize2fs', 'df', 'dmesg'):
            (self.root / 'bin' / name).symlink_to(self.tool)
        # A tiny JSON recorder substitutes for OpenWrt's jshn in this fixture only.
        jshn = self.root / 'jshn.sh'
        jshn.write_text('''json_init() { : > "$FIXTURE/json"; }
json_add_string() { printf 's\\t%s\\t%s\\n' "$1" "$2" >> "$FIXTURE/json"; }
json_add_double() { printf 'n\\t%s\\t%s\\n' "$1" "$2" >> "$FIXTURE/json"; }
json_add_boolean() { printf 'b\\t%s\\t%s\\n' "$1" "$2" >> "$FIXTURE/json"; }
json_dump() { cat "$FIXTURE/json"; }
''')
        maintenance = self.root / 'bin/maintenance'
        maintenance.write_text('#!/bin/sh\necho "simulated maintenance preflight failure"\nexit 1\n')
        maintenance.chmod(0o755)
        code = SOURCE.read_text().replace('/usr/libexec/miaowrt-disk-maintenance', str(maintenance))
        code = code.replace('PATH=/usr/sbin:/usr/bin:/sbin:/bin', f'PATH={self.root}/bin:/usr/sbin:/usr/bin:/sbin:/bin')
        code = code.replace('/usr/share/libubox/jshn.sh', str(jshn))
        for prefix in ('/proc/', '/sys/', '/etc/', '/tmp/miaowrt-'):
            code = code.replace(prefix, str(self.root) + prefix)
        # Only the block-node type check is bypassed; all detection and geometry run.
        check = '[ -b "$device" ] && [ -b "$disk" ]'
        self.assertEqual(code.count(check), 1)
        code = code.replace(check, 'true')
        self.script = self.root / 'helper'
        self.script.write_text(code)

    def run_action(self, action='status'):
        (self.root / 'state.json').write_text(json.dumps(self.state))
        out = subprocess.check_output(['sh', str(self.script), action], text=True,
                                      env={**os.environ, 'FIXTURE': str(self.root)})
        self.state = json.loads((self.root / 'state.json').read_text())
        result = {}
        for line in out.splitlines():
            kind, key, value = line.split('\t', 2)
            result[key] = value if kind == 's' else (value == '1' if kind == 'b' else int(value))
        return result

    def test_legacy_expand_calls_automatic_preflight_before_disk_writes(self):
        r = self.run_action('expand')
        self.assertIn('simulated maintenance preflight failure', r['message'])
        calls = (self.root / 'calls').read_text()
        self.assertNotIn('resize2fs', calls)
        self.assertNotIn('resizepart', calls)

    def test_automatic_preflight_failure_survives_status_refresh(self):
        self.run_action('auto')
        r = self.run_action('status')
        self.assertIn('simulated maintenance preflight failure', r['message'])
        self.assertEqual(r['version'], 'v1.0.0')
        self.assertEqual(r['boot_mode'], 'BIOS')

    def test_shared_root_grows_partition_and_filesystem(self):
        r = self.run_action('grow')
        self.assertTrue(r['success'])
        self.assertEqual(r['phase'], 'complete')
        self.assertLess(r['partition_bytes'] - r['filesystem_size_bytes'], 4096)
        calls = (self.root / 'calls').read_text()
        self.assertIn('resizepart 2', calls)
        self.assertIn('resize2fs /dev/sda2', calls)

    def test_existing_large_partition_only_grows_filesystem(self):
        self.state['end'] = self.state['target']
        (self.sys / 'size').write_text(str(self.state['end'] - 2048 + 1))
        self.assertEqual(self.run_action()['phase'], 'filesystem_pending')
        self.assertTrue(self.run_action('grow')['success'])
        self.assertNotIn('resizepart', (self.root / 'calls').read_text())

    def test_partial_failure_preserves_measured_capacity_and_stops_boot_retry(self):
        self.state['resize'] = 'partial'
        r = self.run_action('grow')
        self.assertFalse(r['success'])
        self.assertTrue(r['filesystem_failed'])
        self.assertEqual(r['filesystem_size_bytes'], 4864 * 4096)
        self.assertFalse((self.root / 'etc/miaowrt-disk-expand.pending').exists())
        before = (self.root / 'calls').read_text()
        self.run_action('boot')
        self.assertEqual(before, (self.root / 'calls').read_text())

    def test_zero_exit_without_actual_growth_is_not_success(self):
        self.state['resize'] = 'noop'
        r = self.run_action('grow')
        self.assertFalse(r['success'])
        self.assertIn('验证未通过', r['message'])

    def test_kernel_reread_requires_reboot_then_finishes_once(self):
        self.state['reread'] = False
        r = self.run_action('grow')
        self.assertTrue(r['pending'])
        self.assertFalse(r['success'])
        self.assertNotIn('resize2fs', (self.root / 'calls').read_text())
        (self.sys / 'size').write_text(str(self.state['end'] - 2048 + 1))
        self.assertTrue(self.run_action('boot')['success'])

    def test_separate_overlay_is_rejected_before_any_partition_tool(self):
        with (self.root / 'proc/self/mountinfo').open('a') as f:
            f.write('2 0 8:3 / /overlay rw - ext4 /dev/sda3 rw\n')
        r = self.run_action('grow')
        self.assertFalse(r['supported'])
        self.assertIn('独立的 /overlay', r['message'])
        self.assertFalse((self.root / 'calls').exists())

    def test_kernel_larger_than_table_is_rejected_before_writes(self):
        (self.sys / 'size').write_text('200000')
        r = self.run_action('grow')
        self.assertFalse(r['supported'])
        self.assertIn('内核识别容量大于分区表容量', r['message'])
        self.assertNotIn('resize2fs', (self.root / 'calls').read_text())
        self.assertNotIn('resizepart', (self.root / 'calls').read_text())

    def test_completed_capacity_overrides_stale_failure_marker(self):
        self.state['end'] = self.state['target']
        self.state['blocks'] = (self.state['end']-2048+1)*512//4096
        (self.sys / 'size').write_text(str(self.state['end']-2048+1))
        (self.root / 'etc/miaowrt-disk-expand.failed').touch()
        r = self.run_action()
        self.assertEqual(r['phase'], 'complete')
        self.assertFalse(r['filesystem_failed'])
        self.assertEqual(r['message'], '')

if __name__ == '__main__':
    unittest.main()
