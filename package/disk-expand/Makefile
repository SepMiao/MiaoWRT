include $(TOPDIR)/rules.mk
include $(INCLUDE_DIR)/kernel.mk

PKG_NAME:=disk-expand
PKG_VERSION:=1.0.0
PKG_RELEASE:=
PKG_LICENSE:=MIT
PKG_BUILD_DEPENDS:=grub2

include $(INCLUDE_DIR)/package.mk

# GRUB .mod files are relocatable ELF modules, not Linux kernel modules.
# strip-kmod would localize the exported symbols required by loadenv.
RSTRIP:=:

define Package/disk-expand
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=MiaoWRT expand shared system and package storage
  DEPENDS:=@USE_APK @TARGET_x86_64 @PACKAGE_grub2 +luci-base +rpcd +parted +resize2fs +dumpe2fs +e2fsprogs +blkid +grub2-editenv
endef

define Package/disk-expand/description
  一键扩容软件分区
endef

define Build/Compile
	python3 ./scripts/build-maintenance.py $(STAGING_DIR_ROOT) $(PKG_BUILD_DIR)/disk-maintenance.cpio.gz ./rescue/init $(STAGING_DIR_HOST)/bin/cpio $(LINUX_DIR)/include/config/kernel.release
	$(INSTALL_DIR) $(PKG_BUILD_DIR)/grub-pc
	$(CP) $(KERNEL_BUILD_DIR)/grub-pc/grub-*/grub-core/{disk,extcmd,loadenv}.mod $(PKG_BUILD_DIR)/grub-pc/
	sha256sum $(STAGING_DIR_IMAGE)/grub2/*-core.img | cut -d' ' -f1 > $(PKG_BUILD_DIR)/grub-pc.sha256
	if [ -f $(STAGING_DIR_IMAGE)/grub2/bootx64.efi ]; then \
		$(INSTALL_DIR) $(PKG_BUILD_DIR)/grub-efi; \
		$(CP) $(KERNEL_BUILD_DIR)/grub-efi/grub-*/grub-core/{disk,extcmd,loadenv}.mod $(PKG_BUILD_DIR)/grub-efi/; \
		sha256sum $(STAGING_DIR_IMAGE)/grub2/bootx64.efi | cut -d' ' -f1 > $(PKG_BUILD_DIR)/grub-efi.sha256; \
	fi
endef

define Package/disk-expand/install
	$(CP) ./files/. $(1)/
	$(INSTALL_DIR) $(1)/usr/share/miaowrt
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/disk-maintenance.cpio.gz $(1)/usr/share/miaowrt/
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/disk-maintenance.cpio.kernel $(1)/usr/share/miaowrt/
	$(CP) $(PKG_BUILD_DIR)/grub-pc $(1)/usr/share/miaowrt/
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/grub-pc.sha256 $(1)/usr/share/miaowrt/
	if [ -d $(PKG_BUILD_DIR)/grub-efi ]; then \
		$(CP) $(PKG_BUILD_DIR)/grub-efi $(1)/usr/share/miaowrt/; \
		$(INSTALL_DATA) $(PKG_BUILD_DIR)/grub-efi.sha256 $(1)/usr/share/miaowrt/; \
	fi
	chmod 0755 $(1)/usr/libexec/miaowrt-disk-maintenance
	chmod 0755 $(1)/usr/libexec/rpcd/miaowrt.disk-expand
	chmod 0755 $(1)/usr/libexec/miaowrt-disk-expand
	chmod 0755 $(1)/etc/init.d/miaowrt-disk-expand
endef

define Package/disk-expand/postinst
#!/bin/sh
if [ -z "$${IPKG_INSTROOT}" ]; then
	/etc/init.d/miaowrt-disk-expand enable
	/etc/init.d/rpcd reload
fi
endef

$(eval $(call BuildPackage,disk-expand))
