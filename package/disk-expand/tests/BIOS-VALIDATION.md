# v1.0.0 BIOS 自动维护验证

环境：QEMU 10.2.1 + SeaBIOS（没有 `/sys/firmware/efi`），768 MiB RAM，MiaoWRT 1.0.6 ext4 combined-efi 混合启动磁盘，以传统 BIOS 模式启动。磁盘 125,045,424 个 512 字节扇区，与用户日志中的约 64GB 容量相同；独立 FAT 启动分区。

安装最终 v1.0.0 APK 和匹配依赖，等待 rpcd 注册。使用旧页面的 `miaowrt.disk-expand expand` RPC 发起一次任务，验证其同样进入全自动流程。随后不下达修复或扩容命令，仅等待和读取结果。

1. BIOS 预检查通过，不再要求 UEFI。
2. 在线扩容复现 `reserved block 32 not at offset 31`。
3. 自动写入一次性 GRUB 启动项并重启，使用 i386-pc 维护模块。
4. 自动进入 initramfs，原始根分区未挂载；自动检查、修复并扩容。
5. 自动重启回正常 OpenWrt。

验证通过：

- `phase=complete`、`boot_mode=BIOS`、`maintenance_scheduled=false`、`filesystem_failed=false`。
- 分区大小 64,006,200,832 字节；ext4 大小 64,006,197,248 字节，使用全部完整 4096 字节块。
- `df` 可用总容量约 58.7 GiB。
- 维护结果为 `success`，单次启动标记已清除。
- 测试文件 SHA-256 在维护前后均为 `51c01c0f5c128b2d36a568f8f3d1209a0a172a3529555c42a118d9d494390dcf`。

10 项流程测试包含旧 `expand` 接口调用自动预检查、预检查失败原因在状态刷新后保留。两个 GRUB 平台的导出符号和模块原始文件哈希均在最终打包阶段验证。

UEFI 全流程的既有验证见 VM-VALIDATION.md；此记录为 v1.0.0 新增 BIOS 路径的验证，不代表所有实体设备已完成测试。
