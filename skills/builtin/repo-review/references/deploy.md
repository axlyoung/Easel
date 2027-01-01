# 部署：Vercel、Cloudflare，还是都不适合

限制和价格 2027 年 1 月 1 日核对，变化很快，**每期用到的数字都要打开链接重查**。

## 先看项目属于哪一种

| 项目类型 | 建议 |
|---|---|
| 静态网站、纯前端 | 两家都行。流量大、图片多选 Cloudflare |
| Next.js 全栈，调用别人的模型 API | **Vercel**，最省事 |
| 轻量接口、流量大、全球访问、要控制成本 | **Cloudflare** Workers |
| Python 接口，依赖不大 | Vercel 的 Python 函数 |
| 有 Dockerfile，要装系统软件 | Cloudflare Containers，或 Railway、Fly.io。Vercel 的容器还是 Beta |
| 一直在后台跑的 Agent，要把文件存在本机 | 普通云服务器 |
| **自己跑模型，要显卡** | **两家都不放模型**。网页放两家任意一家，模型放 GPU 平台，如 Modal、RunPod，或改用模型 API |
| 桌面软件、命令行工具 | 不用部署，讲怎么改成网站服务 |

## 关键限制

| | Vercel 函数 | Cloudflare Workers |
|---|---|---|
| 免费版能商用吗 | [**不能**，Hobby 只限个人或非商业用途](https://vercel.com/legal/terms) | 价格页没有列这项限制，用前看条款 |
| 付费起步 | Pro，价格当期查 | 每月 5 美元起 |
| 内存 | 免费 2GB，Pro 4GB | 128MB |
| 一次能跑多久 | 免费最长 300 秒，Pro 最长 800 秒 | 免费版每次 10 毫秒 CPU，付费最长 5 分钟 CPU，等网络不算 |
| 程序大小 | 250MB，Python 500MB | 64MB |
| 容器 | Beta | Containers，要付费版 |
| 本机存文件 | 只有临时的 500MB | 要用 R2、D1 等存储 |

来源：[Vercel 限制](https://vercel.com/docs/functions/limitations)、[Cloudflare 限制](https://developers.cloudflare.com/workers/platform/limits/)、[Cloudflare 价格](https://developers.cloudflare.com/workers/platform/pricing/)、[Containers](https://developers.cloudflare.com/containers/)

## 做成网站的架构

从这个样子开始，按项目删减，不要每期都一样：

```
用户 → 网页（Vercel 或 Cloudflare）
     → 接口：登录、额度、限流
     → 任务队列
     → 运行项目的地方（容器 / 云服务器 / GPU 平台 / 模型 API）
     → 数据库 + 文件存储
收费：Stripe　　监控：错误、用量、花费
```

超过几秒的任务要进队列，不让用户一直等着网页。

每期必须写清：
- **最小版本**：能收第一个客户，最少需要哪几块
- **每月花费**：按 100 个和 1000 个用户各估一次，写出假设
- **最先撑不住的地方**：通常是模型费用或显卡
- **防止被刷爆**：登录、每人额度、总花费上限
- **用户数据**：存在哪里，多久删除

没有真的部署过，口播说 "here's how I'd set it up"，不说 "here's what I run"。
