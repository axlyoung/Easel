import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { runInNewContext } from 'node:vm';
import { test } from 'node:test';

const require = createRequire(new URL('../../web/frontend/package.json', import.meta.url));
const ts = require('typescript');
const read = path => readFileSync(new URL(`../../web/frontend/src/${path}`, import.meta.url), 'utf8');
const compile = source => ts.transpileModule(source, {
  compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS },
}).outputText;
const lib = {};
runInNewContext(compile(read('lib/accounts.ts')), { exports: lib });

const account = (id, personas, loggedIn = true) => ({
  id, platform: id.split('--')[0], name: '小红书', label: id.includes('--') ? id.slice(-2) : '', personas, loggedIn });
const ids = list => Array.from(list, item => item.id);

test('a persona sees its own accounts, otherwise the accounts nobody claimed', () => {
  const list = [account('xiaohongshu', []), account('xiaohongshu--a1', ['甲', '乙']),
    account('xiaohongshu--b2', ['甲']), account('douyin', ['甲'])];
  assert.deepEqual(ids(lib.usableAccounts(list, 'xiaohongshu', '甲')), ['xiaohongshu--a1', 'xiaohongshu--b2']);
  assert.deepEqual(ids(lib.usableAccounts(list, 'xiaohongshu', '乙')), ['xiaohongshu--a1']);
  assert.deepEqual(ids(lib.usableAccounts(list, 'xiaohongshu', '丙')), ['xiaohongshu']);
  assert.deepEqual(ids(lib.usableAccounts(list, 'douyin', '乙')), []);
  assert.equal(lib.usableAccounts(list, 'xiaohongshu', '').length, 3);
});

test('the calendar shows which account a post went to', () => {
  const list = [account('xiaohongshu', []), account('xiaohongshu--a1', []),
    { ...account('wechat-oa', []), name: '微信公众号' }];
  assert.equal(lib.scheduleTitle(list, '小红书', 'xiaohongshu--a1'), '小红书 · a1');
  assert.equal(lib.scheduleTitle(list, '小红书', 'xiaohongshu'), '小红书');
  assert.equal(lib.scheduleTitle(list, '小红书', undefined), '小红书');
  assert.equal(lib.scheduleTitle(list, '小红书', 'xiaohongshu--ff'), '小红书 · 已删除的账号');
  assert.equal(lib.scheduleTitle([], '小红书', 'xiaohongshu--a1'), '小红书');
  assert.deepEqual(ids(lib.accountsByPlatformName(list, '小红书')), ['xiaohongshu', 'xiaohongshu--a1']);
  assert.deepEqual(ids(lib.accountsByPlatformName(list, '公众号')), ['wechat-oa']);
});

// 取出发布页的选账号逻辑单独执行
const page = ts.createSourceFile('PublishPage.tsx', read('components/PublishPage.tsx'),
  ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
const wanted = ['optionsOf', 'accountsOf', 'toggleAccount'];
const found = [];
(function visit(node) {
  if (ts.isVariableStatement(node) && node.declarationList.declarations.some(d => wanted.includes(d.name.getText(page)))) {
    found.push(node.getText(page));
  }
  ts.forEachChild(node, visit);
})(page);
assert.equal(found.length, wanted.length);

function picker(accounts, persona) {
  const state = { picked: {} };
  const run = () => runInNewContext(compile(`${found.join('\n')}\n({ accountsOf, toggleAccount });`), {
    accounts, persona, picked: state.picked, usableAccounts: lib.usableAccounts,
    setPicked: update => { state.picked = update(state.picked); },
  });
  return { chosen: key => ids(run().accountsOf(key)), toggle: (key, id) => run().toggleAccount(key, id) };
}

test('publishing defaults to one logged-in account and only sends to more when asked', () => {
  const view = picker([account('xiaohongshu--a1', ['甲'], false), account('xiaohongshu--b2', ['甲']),
    account('xiaohongshu--c3', ['甲'])], '甲');
  assert.deepEqual(view.chosen('xiaohongshu'), ['xiaohongshu--b2']);
  view.toggle('xiaohongshu', 'xiaohongshu--c3');
  assert.deepEqual(view.chosen('xiaohongshu'), ['xiaohongshu--b2', 'xiaohongshu--c3']);
  view.toggle('xiaohongshu', 'xiaohongshu--b2');
  view.toggle('xiaohongshu', 'xiaohongshu--c3');
  assert.deepEqual(view.chosen('xiaohongshu'), []);
});

test('publishing never offers an account bound to another persona', () => {
  assert.deepEqual(picker([account('xiaohongshu', ['乙'])], '甲').chosen('xiaohongshu'), []);
});
