'use strict';
'require view';
'require rpc';
'require ui';

const status = rpc.declare({ object: 'miaowrt.apk-signature', method: 'status', reject: true });
const enable = rpc.declare({ object: 'miaowrt.apk-signature', method: 'enable' });
const disable = rpc.declare({ object: 'miaowrt.apk-signature', method: 'disable' });

return view.extend({
	load() {
		return status().then(state => {
			if (typeof state?.enforced !== 'boolean')
				throw new Error(_('无法读取 APK 签名校验状态'));

			return state;
		});
	},

	render(state) {
		const checkbox = E('input', { type: 'checkbox' });
		const statusText = E('p');
		function showState(enforced) {
			checkbox.checked = enforced;
			statusText.textContent = enforced ? _('当前状态：已开启') : _('当前状态：已关闭');
		}
		showState(state.enforced);
		const save = E('button', {
			class: 'btn cbi-button cbi-button-save',
			type: 'button'
		}, _('保存'));

		save.addEventListener('click', async () => {
			save.disabled = checkbox.disabled = true;
			try {
				const result = await (checkbox.checked ? enable() : disable());
				if (!result.saved)
					throw new Error(_('APK 配置未更新'));

				const current = await this.load();
				showState(current.enforced);
				ui.addNotification(null, E('p', {}, _('设置已保存，下一次运行 APK 时生效。')), 'info');
			}
			catch (error) {
				ui.addNotification(null, E('p', {}, error.message), 'error');
			}
			finally {
				save.disabled = checkbox.disabled = false;
			}
		});

		return E('div', {}, [
			E('h2', {}, _('APK 签名校验')),
			E('p', {}, _('关闭后，APK 会接受未签名或签名不受信任的软件包。')),
			E('div', { class: 'cbi-section' }, [
				statusText,
				E('label', {}, [checkbox, ' ', _('启用 APK 签名校验')])
			]),
			save,
			E('p', {}, 'v1.0.0')
		]);
	},

	handleSave: null,
	handleSaveApply: null,
	handleReset: null
});
