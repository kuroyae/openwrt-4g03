"""Generate an experimental RAM-only WLAN diagnostic overlay for the 4G03."""
from pathlib import Path
import re
root = Path(__file__).resolve().parent
src = root/'ref/openwrt-feed'
dst = root/'diagnostic'
target = Path('target/linux/rtkmipsel')
cmd = 'board=TENDA4G03 console=ttyS0,115200 rdinit=/diag-init mtdparts=m25p80:8192k(stock)ro'
def edit(path, changes):
    data = (src/path).read_text()
    for pattern,value in changes:
        data,count = re.subn(pattern,value,data,flags=re.M)
        if count != 1:
            raise ValueError((pattern,count))
    p=dst/path
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(data)
edit('build.config', [
    ('^CONFIG_TARGET_ROOTFS_SQUASHFS=y$', '# CONFIG_TARGET_ROOTFS_SQUASHFS is not set'),
])
edit(target/'rtl8197f/config-4.14', [
    ('^CONFIG_CMDLINE=.*$',f'CONFIG_CMDLINE="{cmd}"'),
    ('^CONFIG_RTL_FLASH_SIZE=0x1000000$','CONFIG_RTL_FLASH_SIZE=0x800000'),
])
# Reuse the upstream empty board setup and internal enum in this diagnostic build.
edit(target/'files/arch/mips/rtl8197f/mach-hh71vm.c', [
    ('"HH71VM", "Alcatel LINKHUB HH71 series"', '"TENDA4G03", "Tenda 4G03 diagnostic"'),
])
mk=target/'image/Makefile'
data=(src/mk).read_text()
def block(name):
    return re.search(r'^define '+re.escape(name)+r'\n.*?^endef$',data,re.M|re.S)[0]
recipe = """# Tenda 4G03 experimental WLAN initramfs only. No flash recipes.
include $(TOPDIR)/rules.mk
include $(INCLUDE_DIR)/image.mk

ifndef CONFIG_TARGET_ROOTFS_INITRAMFS
$(error initramfs required)
endif
ifdef CONFIG_TARGET_ROOTFS_SQUASHFS
$(error flash images disabled)
endif
LZMA_TEXT_START := 0x82000000
KERNEL_LOADADDR := 0x80000000
RAMFS_MAX_SIZE := 25165824
KERNEL_CMDLINE := """+cmd+"""
LOADER_MAKE := $(NO_TRACE_MAKE) -C lzma-loader KDIR=$(KDIR) LINUX_DIR=$(LINUX_DIR)

"""
for name in ['test','filesize','Build/Clean','Image/BuildLoader','Image/Prepare/initramfs']:
    recipe += block(name)+'\n\n'
recipe += """define Image/Prepare
	$(call Image/Prepare/initramfs)
endef

define Image/Build/Initramfs
	$(CP) $(KDIR)/loader-$(SUBTARGET)-hh71vm-ramfs.bin \\
		$(BIN_DIR)/$(IMG_PREFIX)-4g03-wlan-ram.bin
endef

define Image/Build
endef

$(eval $(call BuildImage))
"""
(dst/mk).parent.mkdir(parents=True,exist_ok=True)
(dst/mk).write_text(recipe)
edit(target/'files/arch/mips/rtl8197f/dev_usb.c', [
    (r'(?s)\t/\*\n\t \* HH71VM: SWITCHING THE USB MULTIPLEXER.*?(?=\tREG32\(0xb8000014\) \|= \(1<<3\);)',
     '\t/* Tenda 4G03: leave the unverified GPIO24 mux alone. */\n'),
])
init = dst/target/'base-files/diag-init'
init.parent.mkdir(parents=True,exist_ok=True)
init.write_bytes((root/'diag-init').read_bytes())
init.chmod(0o755)
