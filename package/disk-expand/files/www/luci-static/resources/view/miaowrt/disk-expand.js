'use strict';
'require view';
'require rpc';
'require ui';

const status = rpc.declare({ object: 'miaowrt.disk-expand', method: 'status' });
const expand = rpc.declare({ object: 'miaowrt.disk-expand', method: 'auto' });
const bytes = value => (Number(value || 0) / 1073741824).toFixed(2) + ' GiB';

return view.extend({
 load: status,
 render(state) {
  const content = E('div');
  const button = E('button', { class: 'btn cbi-button cbi-button-action', type: 'button' }, _('一键全自动扩容'));
  const draw = current => {
   button.disabled = !current.supported || current.pending || current.phase === 'complete' || current.maintenance_scheduled;
   button.textContent = current.maintenance_scheduled ? _('正在准备自动维护，请等待重启') : current.phase === 'complete' ? _('已使用全部可并入空间') : (current.phase === 'filesystem_pending' || current.filesystem_failed ? _('继续扩大 ext4 文件系统') : _('一键全自动扩容')); 
   domContent(current);
  };
  const domContent = current => {
   content.replaceChildren();
   if (current.supported) {
    const rows = [
     [_('插件版本'), current.version || _('未知')],
     [_('启动方式'), current.boot_mode || _('未知')],
     [_('存储设备'), current.device + ' (' + current.mountpoint + ')'],
     [_('存储布局'), _('系统、软件包和配置共用 ext4 根分区')],
     [_('当前状态'), ({ complete: _('分区与文件系统均已扩满'), reboot_required: _('分区已扩大，等待重启识别'), filesystem_pending: _('分区已有空间，ext4 文件系统未扩满'), partition_pending: _('有连续未分配空间可并入'), maintenance_scheduled: _('等待自动维护重启') })[current.phase] || _('未完成')],
     [_('分区表容量'), bytes(current.partition_bytes)],
     [_('内核识别的分区容量'), bytes(current.kernel_partition_bytes)],
     [_('ext4 文件系统总大小'), bytes(current.filesystem_size_bytes)],
     [_('系统与软件包共用的可用总容量'), bytes(current.filesystem_bytes)],
     [_('系统与软件包共用的剩余空间'), bytes(current.filesystem_free_bytes)],
     [_('可并入的剩余空间'), bytes(current.available_bytes)],
     [_('扩容后分区大小'), bytes(current.capacity_bytes)],
     [_('ext4 尚可增加的容量'), bytes(current.filesystem_grow_bytes)]
    ];
    rows.forEach(row => content.appendChild(E('p', {}, [E('strong', {}, row[0] + '：'), row[1]])));
   }
   if (current.message || current.pending)
    content.appendChild(E('p', { class: 'alert-message warning' }, current.message || _('请重启路由器以重新读取分区容量；启动后会尝试扩大文件系统，请再次查看结果。')));
   if (current.log)
    content.appendChild(E('details', {}, [E('summary', {}, _('诊断日志')), E('pre', { style: 'white-space: pre-wrap; overflow-wrap: anywhere' }, current.log)]));
  };
  button.addEventListener('click', () => {
   ui.showModal(_('系统与软件包扩容'), [
    E('p', {}, _('将扩大当前 ext4 根分区及其中的文件系统。系统、软件包和配置共用新增容量，不新建或迁移 /overlay。在线扩容失败时将自动重启进入内存维护环境，对未挂载的根分区执行自动检查修复与扩容，然后自动返回系统。过程会断网，无需 SSH 或再次操作。检查修复会修改文件系统元数据。已有其他分区不会删除。插件会先自动备份系统配置；配置备份不包含全部用户文件。期间保持供电。')),
    E('div', { class: 'right' }, [
     E('button', { class: 'btn', click: ui.hideModal }, _('取消')), ' ',
     E('button', { class: 'btn cbi-button cbi-button-action', click: async () => {
      ui.hideModal();
      button.disabled = true;
      try {
       const result = await expand();
       draw(result);
       if (result.maintenance_scheduled) {
        ui.showModal(_('正在自动扩容'), [E('p', { class: 'spinning' }, _('路由器正在重启并进行离线维护，请保持供电。完成后会自动恢复连接。'))]);
        // Require an observed outage before accepting the normal system again.
        // The first reboot is deliberately delayed so the RPC reply can arrive.
        let checking = false;
        const timer = window.setInterval(async () => {
         if (checking) return;
         checking = true;
         try {
          const next = await status();
          if (!next.maintenance_scheduled) {
           window.clearInterval(timer);
           ui.hideModal();
           draw(next);
           ui.addNotification(null, E('p', {}, next.phase === 'complete' ? _('自动维护完成，系统与软件包共用容量已扩满。') : (next.message || _('维护后容量仍未扩满，请查看页面状态。'))), next.phase === 'complete' ? 'info' : 'warning');
          }
         } catch (_) {
          window.clearInterval(timer);
          // Reconnect only after shutdown is observed. A normal reboot may
          // invalidate the RPC session, so use LuCI's HTTP reconnect handler.
          ui.awaitReconnect();
         }
         finally { checking = false; }
        }, 5000);
       }
       ui.addNotification(null, E('p', {}, result.success ? _('容量验证通过，系统与软件包共用存储已扩满全部可并入空间。') : (result.message || _('扩容未完成。'))), result.success ? 'info' : 'warning');
      } catch (error) {
       ui.addNotification(null, E('p', {}, _('请求中断，请刷新页面查看状态：') + error.message), 'error');
       try { draw(await status()); } catch (_) { /* Keep disabled until refresh. */ }
      }
     } }, _('确认扩容'))
    ])
   ]);
  });
  draw(state);
  return E('div', {}, [
   E('h2', {}, _('系统与软件包扩容')),
   E('p', {}, _('适用于 ext4 根分区：系统、软件包和配置共用同一文件系统，无需单独扩大 /overlay。自动合并根分区后方的连续未分配空间，并验证 ext4 实际容量；分区容量可能略大于文件系统可用容量。')),
   content, button
  ]);
 },
 handleSave: null,
 handleSaveApply: null,
 handleReset: null
});
