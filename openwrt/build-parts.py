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
lock['config']['CONFIG_TARGET_ROOTFS_INITRAMFS']='n'
lock['config']['CONFIG_TARGET_ROOTFS_SQUASHFS']='y'
for name in list(lock['config']):
    if name.startswith('CONFIG_TARGET_INITRAMFS_'):
        del lock['config'][name]
jobs = min(8, len(os.sched_getaffinity(0)))
tag = upstream.identity(*sys.argv[1:])
upstream.prepare(src, tree, Path('/cache/downloads'), Path('/work/hh71vm-feed.pub').read_bytes(), tag, lock)
init = tree/'target/linux/rtkmipsel/base-files/diag-init'
psk = secrets.token_hex(12)
assert init.read_text().count('__TEMP_PSK__') == 1
init.write_text(init.read_text().replace('__TEMP_PSK__',psk))
upstream.download(tree, lock, jobs)
upstream.run('make', f'-j{jobs}', 'V=s', cwd=tree)
image, = (tree/'bin/targets').rglob('kernel.payload')
fs = image.with_name('root.squashfs')
if not 0 < image.stat().st_size <= 2560*1024-32 or not 0 < fs.stat().st_size <= 4992*1024-2:
    sys.exit(f"size mismatch {image.stat().st_size} + {fs.stat().st_size}")
import subprocess
extracted=subprocess.check_output(['unsquashfs','-cat',str(fs),'diag-init'])
if extracted != init.read_bytes():
    sys.exit("unexpected init")
files = set(subprocess.check_output(['unsquashfs','-ls',str(fs)],text=True).splitlines())
for name in ('bin/mknod','bin/mount','bin/busybox','sbin/ifconfig','sbin/insmod',
             'usr/sbin/iwpriv','usr/sbin/dnsmasq','usr/sbin/uhttpd','lib/modules/4.14.275/rtl8192cd.ko'):
    if 'squashfs-root/'+name not in files:
        sys.exit('Missing runtime dependency '+name)
if not extracted.index(b'/dev/null c 1 3') < extracted.index(b'dnsmasq -C /dev/null'):
    sys.exit('Initialize /dev before DHCP')
kernel, = (tree/'build_dir').glob('target-*/linux-rtkmipsel*/linux-4.14.*/.config')
resolved = set(kernel.read_text().splitlines())
required = {'CONFIG_SOC_RFE_TYPE_2=y','CONFIG_WLAN_HAL_8197F=y','CONFIG_BAND_2G_ON_WLAN0=y','CONFIG_RTL8192CD=m'}
forbidden = {'CONFIG_SOC_RFE_TYPE_1=y','CONFIG_SOC_EXT_PA=y','CONFIG_SOC_EXT_LNA=y'}
if required - resolved or forbidden & resolved:
    sys.exit(f'Radio mismatch: missing {required-resolved}, unexpected {forbidden & resolved}')
cmd = next(line for line in kernel.read_text().splitlines() if line.startswith('CONFIG_CMDLINE='))
if not all(x in cmd for x in ('TENDA4G03','ttyS0,115200','init=/diag-init','root=/dev/mtdblock2','192k(reserved)ro,2560k(kernel),4992k(rootfs),448k(data)ro')):
    sys.exit('Unexpected kernel command line: '+cmd)
if not 0 < image.stat().st_size < 24*1024*1024:
    sys.exit('Unexpected image size')
out=Path('/output')
(out/'wifi.txt').write_text('Tenda-OpenWrt-Test\n'+psk+'\n')
for path, name in [(image,image.name),(fs,fs.name),(kernel,'kernel.config'),(tree/'.config','build.config')]:
    shutil.copyfile(path,out/name)
(out/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n' for p in sorted(out.iterdir()) if p.suffix in ('.payload','.squashfs','.config')))
