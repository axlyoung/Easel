import type { AccountItem } from './api';

/** 账号的显示名：平台名，有备注名时带上备注，例如「小红书 · 主号」。 */
export function accountTitle(account: Pick<AccountItem, 'name' | 'label'>): string {
  return account.label ? `${account.name} · ${account.label}` : account.name;
}

/**
 * 某画像在某平台能用的账号：绑定了它的优先；一个都没有时用没绑任何画像的账号。
 * 绑给别的画像的账号不会出现。规则与后端 account_registry.usable_accounts 一致。
 */
export function usableAccounts(accounts: AccountItem[], platform: string, persona: string): AccountItem[] {
  const all = accounts.filter((item) => item.platform === platform);
  if (!persona) return all;
  const bound = all.filter((item) => item.personas.includes(persona));
  return bound.length ? bound : all.filter((item) => item.personas.length === 0);
}
