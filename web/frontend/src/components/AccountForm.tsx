import { useState } from 'react';
import { createAccount, updateAccount, deleteAccount } from '../lib/api';
import type { AccountItem } from '../lib/api';
import { accountTitle } from '../lib/accounts';

interface AccountFormProps {
  account?: AccountItem;        // 有值 = 改已有账号，无值 = 添加账号
  platforms: { platform: string; name: string }[];
  personas: string[];
  initialPersonas: string[];
  onClose: () => void;
  onSaved: (account: AccountItem) => void;
  onDeleted: (id: string) => void;
}

/** 添加账号 / 改备注名和绑定画像。画像可多选：一个账号能给多个画像用。 */
export default function AccountForm({
  account, platforms, personas, initialPersonas, onClose, onSaved, onDeleted,
}: AccountFormProps) {
  const [platform, setPlatform] = useState(account?.platform || platforms[0]?.platform || '');
  const [label, setLabel] = useState(account?.label || '');
  const [bound, setBound] = useState<string[]>(account?.personas || initialPersonas);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  // 已绑定但画像已不在列表里的也要显示，否则没法取消
  const choices = [...new Set([...personas, ...(account?.personas || [])])];

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError('');
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : '保存失败，请重试');
      setBusy(false);
    }
  };
  const save = () => run(async () => {
    onSaved(account
      ? await updateAccount(account.id, { label, personas: bound })
      : await createAccount({ platform, label, personas: bound }));
  });
  const remove = () => {
    if (!account || !window.confirm(`确定删除「${accountTitle(account)}」？登录态会一起清除，不影响平台上的账号本身。`)) return;
    void run(async () => {
      await deleteAccount(account.id);
      onDeleted(account.id);
    });
  };
  const toggle = (name: string) => setBound((list) =>
    list.includes(name) ? list.filter((item) => item !== name) : [...list, name]);

  return (
    <div className="overlay" onClick={busy ? undefined : onClose}>
      <div className="modal account-form" role="dialog" aria-modal="true"
        aria-label={account ? '设置账号' : '添加账号'} onClick={(e) => e.stopPropagation()}>
        <h3>{account ? `设置 ${accountTitle(account)}` : '添加账号'}</h3>
        {!account && (
          <label className="field-label">平台
            <select className="field" value={platform} onChange={(e) => setPlatform(e.target.value)}>
              {platforms.map((item) => <option key={item.platform} value={item.platform}>{item.name}</option>)}
            </select>
          </label>
        )}
        <label className="field-label">备注名{account?.isDefault ? '（可选）' : ''}
          <input className="field" value={label} maxLength={30} autoFocus placeholder="例如：主号、评测号"
            onChange={(e) => setLabel(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.nativeEvent.isComposing && !busy) void save(); }} />
        </label>
        <div className="field-label">给哪些画像用（可多选）</div>
        {choices.length === 0
          ? <div className="account-card-note">还没有画像，可以先建账号，以后再绑定。</div>
          : <div className="account-personas">
            {choices.map((name) => (
              <button key={name} type="button" className={`chip ${bound.includes(name) ? 'active' : ''}`}
                aria-pressed={bound.includes(name)} onClick={() => toggle(name)}>{name}</button>
            ))}
          </div>}
        <div className="account-card-note">都不选 = 不限画像；选了就只给选中的画像用。</div>
        {error && <div className="account-error" role="alert">{error}</div>}
        <div className="account-form-actions">
          <button className="btn btn-primary" disabled={busy} onClick={save}>{busy ? '处理中…' : '保存'}</button>
          <button className="btn" disabled={busy} onClick={onClose}>取消</button>
          {account && !account.isDefault && (
            <button className="btn btn-ghost account-delete" disabled={busy} onClick={remove}>删除账号</button>
          )}
        </div>
      </div>
    </div>
  );
}
