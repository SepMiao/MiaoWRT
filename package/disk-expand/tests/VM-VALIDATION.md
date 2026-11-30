# 全自动维护验证记录

验证环境：QEMU 10.2.1，OVMF UEFI，x86_64，768 MiB RAM，源码目录生成的 MiaoWRT 1.0.6 ext4 EFI 固件。仅使用隔离虚拟磁盘，未操作真实设备。

使用与 LuCI 相同的 `miaowrt.disk-expand auto` RPC。准备软件包并等待 rpcd 注册后发起一次维护任务，后续不发送扩容或修复命令，仅在自动返回正常启动后读取结果。

## 结果

| 磁盘 | 初始 ext4 | 在线扩容 | 自动内存维护后 |
| --- | --- | --- | --- |
| 2 GiB | 512 MiB | 复现 `reserved block 32 not at offset 31`，部分增长到 640 MiB | 2,130,423,808 字节；`phase=complete` |
| 125,045,424 个 512 字节扇区 | 512 MiB | 同样复现原错误 | 64,006,197,248 字节；`phase=complete` |

64GB 测试的分区大小为 64,006,200,832 字节，ext4 使用全部完整 4096 字节块，尾部差 3584 字节。`df` 显示总可用容量 58.7 GiB、剩余 58.5 GiB；文件系统元数据使其小于分区容量，这是正常差异。

维护日志确认：

```text
Entered RAM maintenance; original root is not mounted.
Offline repair and full filesystem growth verified.
```

结果文件为 `success`。正常系统状态：`maintenance_scheduled=false`、`pending=false`、`filesystem_failed=false`、`filesystem_grow_bytes=0`。GRUB 单次启动标记已清除。状态 RPC 的 `success` 是当前操作返回值，完成状态以 `phase=complete` 表示。

维护前后 `/etc/disk-expand-preserve-test` 内容哈希保持一致：

```text
51c01c0f5c128b2d36a568f8f3d1209a0a172a3529555c42a118d9d494390dcf
```

配置备份已自动写入启动分区。正常启动项保留，维护完成后自动返回它。

## 本次修正及回归保护

- 正常 OpenWrt x86 的 `/boot` 是 FAT 分区 `/boot` 子目录的 bind 挂载；修正运行系统的 GRUB 路径和启动程序检查方式。
- 将 jshn 返回的浮点容量表示规范化成整数字节，再进行几何验证。
- 禁止打包流程对 GRUB 模块执行 Linux 内核模块 strip，保留 `grub_disk_write` 等导出符号。`check_grub_modules.py` 可检查最终 ipkg staging 目录。
- 已验证最终 APK 的 LuCI、菜单、ACL、RPC、后端脚本、维护镜像及 GRUB 模块哈希。

这不是所有实体硬件的认证。BIOS 启动、不同内核/GRUB、不受支持的存储驱动、启动空间不足、内存不足等条件会被预检查拒绝；严重文件系统或硬件故障也不保证自动修复成功。
