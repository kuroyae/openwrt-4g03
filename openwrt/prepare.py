"""Generate an experimental split WLAN diagnostic overlay for the 4G03."""
from pathlib import Path
import re
root = Path(__file__).resolve().parent
src = root/'ref/openwrt-feed'
dst = root/'diagnostic'
target = Path('target/linux/rtkmipsel')
cmd = 'board=TENDA4G03 console=ttyS0,115200 init=/diag-init root=/dev/mtdblock2 rootfstype=squashfs ro mtdparts=m25p80:192k(reserved)ro,2560k(kernel)ro,4992k(rootfs)ro,448k(data)ro'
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
    ('^CONFIG_TARGET_ROOTFS_INITRAMFS=y$', '# CONFIG_TARGET_ROOTFS_INITRAMFS is not set'),
])
edit(target/'rtl8197f/config-4.14', [
    # Stock /proc/wlan0/mib_rf reports rfe_type 2 (on-chip PA and LNA).
    ('^CONFIG_SOC_RFE_TYPE_1=y$', '# CONFIG_SOC_RFE_TYPE_1 is not set'),
    ('^# CONFIG_SOC_RFE_TYPE_2 is not set$', 'CONFIG_SOC_RFE_TYPE_2=y\n# CONFIG_RF_DPK_SETTING_SUPPORT is not set'),
    ('^CONFIG_SOC_EXT_PA=y$', '# CONFIG_SOC_EXT_PA is not set'),
    ('^CONFIG_SOC_EXT_LNA=y$', '# CONFIG_SOC_EXT_LNA is not set'),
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
recipe = """# Experimental 4G03 components only. No updater or combined image.
include $(TOPDIR)/rules.mk
include $(INCLUDE_DIR)/image.mk

ifndef CONFIG_TARGET_ROOTFS_SQUASHFS
$(error squashfs required)
endif
FLASH_TEXT_START := 0x80A00000
KERNEL_LOADADDR := 0x80000000
KERNEL_CMDLINE := """+cmd+"""
LOADER_MAKE := $(NO_TRACE_MAKE) -C lzma-loader KDIR=$(KDIR) LINUX_DIR=$(LINUX_DIR)

"""
for name in ['Build/Clean','Image/BuildLoader','Image/Prepare/flash']:
    recipe += block(name)+'\n\n'
recipe += """define Image/Prepare
	$(call Image/Prepare/flash)
endef

define Image/Build/squashfs
	$(CP) $(KDIR)/loader-$(SUBTARGET)-hh71vm-flash.bin $(BIN_DIR)/kernel.payload
	$(CP) $(KDIR)/root.squashfs $(BIN_DIR)/root.squashfs
endef

define Image/Build
	$(call Image/Build/$(1),$(1))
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
# The V1 stock SquashFS superblock uses the little-endian "nice" magic.
patch = dst/target/'patches-4.14/950-4g03-squashfs.patch'
patch.parent.mkdir(parents=True,exist_ok=True)
patch.write_text("""--- a/fs/squashfs/super.c
+++ b/fs/squashfs/super.c
@@ -122,5 +122,8 @@
 \t/* Check it is a SQUASHFS superblock */
 \tsb->s_magic = le32_to_cpu(sblk->s_magic);
+\t/* Tenda 4G03 V1 SquashFS tag. Keep the standard filesystem type. */
+\tif (sb->s_magic == 0x6563696e)
+\t\tsb->s_magic = SQUASHFS_MAGIC;
 \tif (sb->s_magic != SQUASHFS_MAGIC) {
 \t\tif (!silent)
 \t\t\tERROR("Can't find a SQUASHFS superblock on %pg\\n",
""")
