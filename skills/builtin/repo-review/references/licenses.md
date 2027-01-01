# 协议：能不能商用

先看脚本给的结果，再读 LICENSE 原文。这里是常见情况，不是法律意见。

| 协议 | 能商用吗 | 做成网站要注意 | 口播怎么说 |
|---|---|---|---|
| MIT、BSD、ISC | 能 | 保留版权声明 | "Do almost anything. Keep the notice." |
| Apache-2.0 | 能 | 保留声明，注明改动，不能用它的商标 | "Same deal, but you don't get the name or the logo." |
| MPL-2.0、LGPL | 能 | 改过的那部分要公开 | "Change their files, share those files." |
| GPL | 能 | 只在自己服务器上运行，一般不用公开。把软件发给用户，就要公开源码 | "Fine on your server. Ship it as an app, and you owe people the source." |
| **AGPL** | 能，条件重 | 改过再做成网站，要向网站用户提供改过的源码 | "Change it, put it online, and your users can ask for your code." |
| BSL、SSPL、Elastic | 看条款 | 多半禁止做成跟原厂竞争的托管服务 | "Free, until you compete with them." |
| CC BY-NC、只限研究 | 不能 | — | "Not for business. Full stop." |
| 没有协议 | 默认不能 | 要作者书面同意 | "Public isn't the same as free to use." |
| 脚本显示 NOASSERTION | 必须读原文 | 常见的是标准协议加附加条件 | 说出具体条件 |

每次都要查：

1. **代码和模型权重分开看。** 代码是 MIT，权重可能只限研究。
2. **附加条件**：收入或用户数超过多少要买授权、必须显示它的标志、禁止做托管服务。
3. **目录里有没有企业版。** 常见的是 `ee/` 或 `enterprise/` 文件夹，另有协议。
4. **以后会不会变。** 看看以前改过协议没有。改了以后，旧版本通常仍按旧协议。
5. **名字和标志。** 能用代码，不等于能用它的名字卖产品。

结论只有三种：**Yes / Yes, with conditions / No**。条件要写具体数字和做法。
