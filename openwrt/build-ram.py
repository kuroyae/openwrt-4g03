"""Build only the WLAN diagnostic image, skipping the Alcatel release pipeline."""
from pathlib import Path
import secrets, os, sys, shutil, hashlib
src = Path('/src')
sys.path.insert(0, str(src/'autobuild'))
import build as upstream
tree = Path('/build/openwrt')
lock = upstream.read_json(src/'autobuild/lock.json')
for name, entry in lock['upstream'].items():
    entry['url'] = f'https://github.com/openwrt/{name}.git'
lock['config']['CONFIG_TARGET_ROOTFS_INITRAMFS']='y'
lock['config']['CONFIG_TARGET_ROOTFS_SQUASHFS']='n'
jobs = min(8, len(os.sched_getaffinity(0)))
tag = upstream.identity(*sys.argv[1:])
upstream.prepare(src, tree, Path('/cache/downloads'), Path('/work/hh71vm-feed.pub').read_bytes(), tag, lock)
init = tree/'target/linux/rtkmipsel/base-files/diag-init'
psk = secrets.token_hex(12)
assert init.read_text().count('__TEMP_PSK__') == 1
init.write_text(init.read_text().replace('__TEMP_PSK__',psk))
upstream.download(tree, lock, jobs)
upstream.run('make', f'-j{jobs}', 'V=s', cwd=tree)
image, = (tree/'bin/targets').rglob('*-4g03-wlan-ram.bin')
raw, = (tree/"build_dir").glob("target-*/linux-rtkmipsel*/vmlinux-initramfs")
payload = raw.read_bytes()
if not all(x in payload for x in (b"diag-init\0", b"Tenda-OpenWrt-Test", b"passphrase="+psk.encode(), b"rtl8192cd.ko\0", b"usr/sbin/iwpriv\0", b"usr/sbin/dnsmasq\0", b"sbin/insmod\0", b"usr/sbin/uhttpd\0", b"bin/ifconfig\0")):
    sys.exit("Missing WLAN diagnostic files in initramfs")
kernel, = (tree/'build_dir').glob('target-*/linux-rtkmipsel*/linux-4.14.*/.config')
cmd = next(line for line in kernel.read_text().splitlines() if line.startswith('CONFIG_CMDLINE='))
if not all(x in cmd for x in ('TENDA4G03','ttyS0,115200','rdinit=/diag-init','8192k(stock)ro')):
    sys.exit('Unexpected kernel command line: '+cmd)
if not 0 < image.stat().st_size < 24*1024*1024:
    sys.exit('Unexpected image size')
out=Path('/output')
(out/'wifi.txt').write_text('Tenda-OpenWrt-Test\n'+psk+'\n')
for path, name in [(image,image.name),(kernel,'kernel.config'),(tree/'.config','build.config')]:
    shutil.copyfile(path,out/name)
(out/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n' for p in sorted(out.iterdir()) if p.suffix in ('.bin','.config')))
