# LURE X 知识库维护工作流

知识库地址：https://kb.lurexfishing.com.au（计划中）
官网：https://lurexfishing.com.au

## 一、原则（每次改动前先看）

1. **品质第一。** 这个网站是给 AI 看的「LURE X 官方说明书」。AI 只要发现一处价格不对、一个死链或者两处说法打架，就会降低对整个网站的信任。所以宁可少写，也不写错。
2. **官网是唯一来源。** 商品、价格、库存、分类、博客都从官网同步过来。要改内容就**在 Shopify 里改**，然后重新同步。不要手改 `site/` 里的文件，下次同步会被覆盖。
3. **只写核实过的事实。** 品牌关系、保修条款、运费门槛这类话，必须是 Chuqi 确认过的，或者官网上已经公开写着的。不编口号，不写别家价格，不写没证据的「最好」「第一」。
4. **知识库和官网必须一致。** 包邮门槛、保修、代理品牌这些说法，官网和知识库要一字不差。两边打架时先问 Chuqi 以哪个为准，然后两边一起改。
5. **不通过检查就不发布。** `check.py` 报 FAIL 的版本不能上线。

## 二、每天（自动，在 GitHub 上运行）

网站放在 GitHub Pages 上。每天墨尔本时间早上 4 点，GitHub Actions（`.github/workflows/update.yml`）会在云端自动运行下面这些步骤，不需要电脑开着：

1. `sync.py`：从官网拉取全部商品、分类、博客和店铺页面。
2. `build.py`：生成网站，并把新品、下架、改价、到货/售罄和新文章写进公开的更新记录（changelog.html）。
3. `check.py`：质量检查。有任何一项 FAIL 就停止，**不发布**，检查报告保存在当次运行的 check-report 里。
4. 发布到 GitHub Pages，然后运行 `indexnow.sh` 通知 Bing 收录。

想马上更新时（比如刚上了一批新品）：打开 GitHub 仓库 → Actions → Daily update → Run workflow。如果要在更新记录里写一句话（比如改了政策），填在 note 里。

在本地预览一次更新：`sh update.sh`（只生成和检查，不发布）。

**如果某天自动更新失败**，GitHub 会发邮件通知。先看 check-report 写了什么问题，然后在官网或 `content/` 里改正。修好之前，线上会继续显示最后一次通过检查的版本，错误内容不会发出去。

## 三、遇到这些事时怎么做

| 发生了什么 | 在哪里改 | 然后 |
|---|---|---|
| 上新商品 | Shopify 后台（按下面第四节的上新标准） | 等第二天自动同步，或者马上运行 `sh update.sh` |
| 改价、打折、库存变化 | Shopify 后台 | 自动同步。更新记录会自动写上 |
| 商品下架 | Shopify 后台 | 自动同步，商品页会自动消失，更新记录写「No longer listed」 |
| 新博客文章 | Shopify 博客 | 自动同步，生成指南页，更新记录写「New guide」 |
| 包邮门槛变了 | `build.py` 里的 `FREE_SHIP`，**并且**同时改 Shopify 运费设置、官网运费页和 FAQ、客服 skill | `NOTE="Free shipping threshold is now $xxx" sh update.sh` |
| 保修、退货条款变了 | 官网的政策页，以及 `content/policies.md` | `NOTE="Warranty terms updated" sh update.sh` |
| 新增官方代理品牌 | `build.py` 里的 `DISTRIBUTOR` 和 `BRAND_INTRO`，`content/index.md`，`content/quality.md`，`ORG` 的 description；官网的保修/正品页也要同步写上 | 用 NOTE 写进更新记录 |
| 新自有品牌（Signature） | `build.py` 里的 `SIGNATURE` 和 `BRAND_INTRO`；规格表放在 `~/lurex-sponsor-posters/listing/out/<handle>.json` | 运行 `update.sh` |
| 官网新增页面（如新政策页） | `sync.py` 里的 `PAGES` 列表 | 运行 `update.sh` |
| 网址、邮箱、社交账号变了 | `build.py` 顶部的 `STORE`、`EMAIL`、`SOCIAL`，以及 `content/index.md` | 运行 `update.sh` |
| 有人反馈知识库写错了 | 找到来源。先改官网，只有手写页才改 `content/` | 运行 `update.sh`，并用 NOTE 写明修正了什么 |

## 四、上新标准（商品会越来越多，每一款都要达标）

AI 读的是官网的商品描述，所以描述的质量就是知识库的质量。每款新品上架前确认以下几点：

- **描述至少 40 个英文词**，写清楚：用途或钓法、目标鱼种、关键规格、和同系列其他型号的区别。
- **规格用数字**：长度、自重、饵重范围、PE 线号、齿比、容线量。不用「超轻」「很强」这类形容词代替。
- **Vendor 填准确的品牌名**，同一个品牌全店只用一种写法（比如都写 `Daiwa`，不要有的写 `DAIWA`）。
- **Product type 要填**，并且加进正确的分类集合。
- **主图用纯产品图**，不出现人和渔获，同系列风格统一。
- **价格以 AUD 含 GST 计**；多规格商品每个规格单独标价。
- 自有品牌或代理品牌的新品，要补上规格表 json。

`check.py` 会对描述太短、没有图片的商品报 WARN，列在 `check-report.md` 的 WARN 部分。WARN 不阻止上线，但要尽快在 Shopify 里补好。

## 五、每月复查（每月 1 号，大约 30 分钟）

1. 随机打开 5 个知识库商品页，和官网对比价格、库存和规格。
2. 分别问 ChatGPT、Perplexity、Gemini 和 Copilot：「LURE X FISHING 的官网是哪个？」「LURE X 代理哪些品牌？」「LURE X 满多少包邮？」，把回答记在本文件末尾的复查记录里。答错的，找原因修。
3. 在 Google Search Console 看知识库的收录数量和报错。
4. 把 `check-report.md` 里的 WARN 清零。
5. 看一遍 `content/` 里的手写页，有没有过时的说法（季节、活动、门槛）。

## 六、文件说明

| 文件 | 作用 |
|---|---|
| `update.sh` | 一键更新：同步 → 生成 → 检查 → 部署 → 通知 |
| `sync.py` | 从官网拉取数据到 `data/shop/` |
| `build.py` | 生成 `site/`。品牌事实、门槛、代理品牌都在文件顶部 |
| `check.py` | 质量检查，结果写入 `check-report.md` |
| `content/index.md` | 品牌事实页（首页）和常见问题 |
| `content/quality.md` | 品质标准页：怎么验货，以及知识库怎么保证准确 |
| `content/policies.md` | 运费、退货、保修摘要 |
| `data/history.json` | 更新记录的数据。**不要删**，删了更新记录会从头开始 |
| `DEPLOY.md` | 第一次上线步骤，以及让 AI 知道网址的渠道 |

## 七、check.py 检查哪些项目

- **数据新鲜度**：超过 1 天没同步就不发布。
- **完整性**：官网每一个商品和每一篇文章都有对应页面，商品数和官网一致。
- **每一页**都要有：标题（不能重复）、描述、官网地址栏、最后更新日期、有效的结构化数据。
- **没有残留**的占位符、TODO 或草稿字样。
- **包邮门槛**：全站出现的门槛数字都必须等于 `FREE_SHIP`。
- **链接和图片**：没有死链，没有缺失的图片。
- **商品**：每个商品都有价格，并且有去官网购买的链接。
- **品牌事实**：首页仍然写明三个官方代理品牌；llms.txt 开头写着官网地址和联系邮箱。

## 复查记录

| 日期 | 检查人 | AI 回答是否正确 | 发现的问题 / 处理 |
|---|---|---|---|
| | | | |
