include $(TOPDIR)/rules.mk

PKG_NAME:=apk-signature
PKG_VERSION:=1.0.0
PKG_RELEASE:=

include $(INCLUDE_DIR)/package.mk

define Package/apk-signature
  SECTION:=base
  CATEGORY:=Base system
  TITLE:=Disable APK signature enforcement
  DEPENDS:=@USE_APK +luci-base +rpcd
  PKGARCH:=all
endef

define Package/apk-signature/description
	开启/关闭APK签名校验
endef

define Package/apk-signature/conffiles
/etc/apk/config
endef

define Package/apk-signature/postinst
#!/bin/sh
if [ -z "$${IPKG_INSTROOT}" ]; then
	/etc/init.d/rpcd reload
fi
endef

define Build/Compile
endef

define Package/apk-signature/install
	$(INSTALL_DIR) $(1)/etc/apk
	printf '%s\n' allow-untrusted > $(1)/etc/apk/config
	chmod 0644 $(1)/etc/apk/config
	$(CP) ./files/. $(1)/
	chmod 0755 $(1)/usr/libexec/rpcd/miaowrt.apk-signature
endef

$(eval $(call BuildPackage,apk-signature))
