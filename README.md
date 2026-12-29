# Tenda 4G03 WLAN component test

Separate experimental OpenWrt 19.07 kernel and SquashFS components for the RTL8197F-based 4G03 with 64 MiB RAM. Derived from [HH71VM](https://github.com/sowarden/hh71vm-openwrt) at revision 201b0e1782b030159fc82b6c1b2eacaec5bb46c7. The workflow fetches the upstream sources and generates a diagnostic overlay.

**Do not flash this image or upload it to the stock web UI.** A safe RAM loading path for this board has not been verified. The original Alcatel load address is outside this board's RAM. No physical boot or RF calibration tests have been performed.

The diagnostic attempts to start wlan0 on 2.4 GHz channel 6 with WPA2-PSK, DHCP and a local status page at http://192.168.77.1/. It does not start SSH, forwarding, LTE or normal OpenWrt init. Intended for isolated bench testing only.

Each build generates a new PSK. The components and wifi.txt are packaged together and encrypted to the public certificate in openwrt/recipient.pem. Forks must replace it with their own certificate before building. Keep private keys outside the repository.

This branch tests a proposed 2560 KiB kernel and 4992 KiB root filesystem split inside KernelFS. The split differs from the stock dynamic root filesystem offset. The vendor web package format, boot behavior and recovery path are unverified. Neither component is a web update. No combined image is generated.

The root mount stays read-only. Only kernel and rootfs are eligible for future maintenance using the MTD subsystem. The first 192 KiB and the last 448 KiB remain marked read-only. The diagnostic does not implement sysupgrade.
