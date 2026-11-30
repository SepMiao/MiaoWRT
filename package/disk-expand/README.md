# 系统与软件包一键扩容

`disk-expand v1.0.0` 为 OpenWrt ext4 根分区提供 LuCI 全自动扩容。系统、软件包和配置共用同一个 ext4 文件系统，不新建或迁移 `/overlay`。

## 用户操作

安装后进入 **MiaoWRT → 系统与软件包扩容**，点击“一键全自动扩容”并确认一次。后续无需 SSH、救援 U 盘或再次下达命令。

1. 自动检查根分区、启动方式、维护镜像、内核/GRUB 匹配关系、启动分区空间和内存。
2. 将根分区后方连续未分配空间并入根分区，尝试在线扩大 ext4。
3. 若在线扩容失败或需要重新识别分区容量，自动备份系统配置并安排一次性内存维护启动。
4. 自动重启进入自带 initramfs，使用 UUID 和原始起始位置/容量重新验证目标；根分区始终未挂载。
5. 自动运行 `e2fsck -f -y`、`resize2fs`、再次检查与超级块容量验证，将结果保存到启动分区。
6. 自动重启回正常系统。LuCI 等待断线恢复并重新显示容量；无需再点击扩容。

配置备份位于 `/boot/grub/miaowrt-disk-expand-config.tgz`，不等于完整用户文件备份。检查修复会修改文件系统元数据；无法保证修复任意硬件故障或严重损坏。过程须保持供电。

## 支持条件

- x86_64、BIOS 或 UEFI 启动、OpenWrt 标准 GRUB 布局；独立 FAT 或 ext4 启动分区（UEFI 要求 FAT）。
- 直接挂载为 `/` 的 ext4 GPT 分区或 MBR 主分区；拒绝独立 `/overlay`、squashfs、loop、LVM、RAID、逻辑分区。
- 软件包中的维护镜像内核版本以及 GRUB 模块/启动程序须与当前固件匹配。因此这个包须使用相应固件源码和构建产物编译，不是可随意跨版本安装的 noarch 包。
- 启动分区须能容纳维护镜像和配置备份，另留至少 2 MiB 空间；可用内存至少 128 MiB。
- BIOS 模式验证 `/boot/grub/core.img`，UEFI 模式验证整块启动分区内的 EFI 启动程序哈希，分别选择匹配的模块，不能混用两种模块。
- 当前源码的 SATA、NVMe、USB 存储和 ext4 驱动须内建于内核；initramfs 额外包含 FAT/NLS 模块。使用其他模块化存储驱动的设备需要扩充维护镜像。

OpenWrt x86 会将 FAT 分区的 `/boot` 子目录再次绑定到 `/boot`；正常系统使用 `/boot/grub`，内存环境挂载整块 FAT 分区后使用 `/boot/boot/grub`。脚本分别处理这两种视图。

## 自动返回与状态

`auto` 和旧页面使用的 `expand` RPC 均执行全自动流程；在线扩容仅作为内部 `grow` 阶段。页面显示插件版本和 BIOS/UEFI 模式。自动维护预检查或准备失败会写入 `/etc/miaowrt-disk-expand.last-error`，后续状态刷新仍显示具体原因；诊断日志可直接在 LuCI 展开查看，不必再次通过 SSH 读取。


GRUB 在加载维护内核前先清除单次维护标记；只有保存成功才选择维护启动项。下次启动返回原有正常启动项，防止反复进入维护。原 GRUB 配置保存在 `/boot/grub/grub.cfg.disk-expand.backup`，原有正常启动项不会被删除。

维护完成后会在 `/boot/grub/miaowrt-disk-expand.result` 和 `.log` 保存结果，启动服务将日志恢复到 `/tmp/miaowrt-disk-expand.log`。失败时显示未完成，正常启动后不自动重复修复。

页面分别显示分区表容量、内核识别容量、ext4 总大小、可用总容量和剩余空间。只有分区与 ext4 全部扩满才报告完成；`resize2fs` 成功退出本身不足以认定完成。

## 构建

固件构建配置须启用 `grub2-efi`，构建依赖使用源码包名 `grub2`（`efi` 是变体，不是 `/host` 这样的构建类型）。依赖包括 LuCI、rpcd、parted、resize2fs、dumpe2fs、e2fsprogs、blkid、grub2-editenv。构建时根据固件配置生成 BIOS/UEFI 对应 GRUB 模块。维护镜像会打包目标架构工具及其动态库，并携带匹配的 GRUB 模块。GRUB `.mod` 必须保留导出符号，禁止对它们使用 Linux 内核模块的 strip 流程。

```sh
make package/disk-expand/compile CONFIG_PACKAGE_disk-expand=m CONFIG_PACKAGE_blkid=m CONFIG_PACKAGE_grub2-editenv=m V=s -j4
```

构建输出 `disk-expand-1.0.0.apk`，对外发布文件名为 `disk-expand-v1.0.0.apk`，可通过 LuCI 软件包页面安装。依赖需要匹配的软件源，或随安装包一起提供。

## 验证

```sh
python3 tests/test_geometry.py
python3 tests/test_workflow.py
```

上述测试使用临时磁盘镜像/模拟设备，验证分区边界和容量判断。完整自动维护另外使用隔离的 QEMU UEFI 虚拟机验证；实机适用性仍由上述预检查条件限定。
