# LURE X 知识库：上线步骤与通知 AI 的渠道

官网：https://lurexfishing.com.au
知识库（计划地址）：https://kb.lurexfishing.com.au

## 每次更新

日常维护见 WORKFLOW.md，一键更新：`sh update.sh`（同步 → 生成 → 检查 → 部署）。


```
cd ~/lurex-kb
uv run -q --python 3.12 --with markdown --with markdownify --with beautifulsoup4 python -I sync.py    # 从官网公开接口拉全店数据，约 3 分钟
uv run -q --python 3.12 --with markdown --with markdownify --with beautifulsoup4 python -I build.py   # 生成 site/
```

- 包邮门槛在 build.py 的 `FREE_SHIP` 一处修改。
- 官方代理品牌在 `DISTRIBUTOR` 里设置。

## 第一次上线（GitHub Pages）

1. **Chuqi**：在终端运行 `~/bin/gh auth login --web`，然后在浏览器里输入终端上显示的一次性代码，点授权。
2. 建公开仓库 `lurex-kb`，推送代码（每次推送前先问 Chuqi）。
3. 打开 Pages，来源选 GitHub Actions；在 Pages 设置里把自定义域名设为 `kb.lurexfishing.com.au`，并开启 Enforce HTTPS。
4. **Chuqi**：在 GoDaddy 的 DNS 里加一条 CNAME 记录：名称填 `kb`，值填 `<GitHub 用户名>.github.io`。
5. 之后每天由 GitHub Actions 自动更新，见 WORKFLOW.md 第二节。

## 让 AI 知道网址的渠道

| 渠道 | 作用 | 由谁做 |
|---|---|---|
| 每页顶栏和页脚写明 "Official website: lurexfishing.com.au" | AI 读到任何一页都能看到官网地址 | 已完成 |
| 首页的「Official website」一节，以及常见问题里的「What is the official website」 | 直接回答「官网是哪个」 | 已完成 |
| JSON-LD：OnlineStore 写入 url 和 sameAs（Instagram、Facebook、知识库），另有两个 WebSite | 搜索引擎和 AI 用来认定品牌实体 | 已完成 |
| llms.txt 和 llms-full.txt，开头就写官网地址 | 让 AI 爬虫一次读完全站 | 已完成 |
| sitemap.xml 和 robots.txt（对所有爬虫开放） | 便于被收录 | 已完成 |
| IndexNow：每次发布后 GitHub Actions 自动运行 `indexnow.sh` | 通知 Bing 收录新内容；ChatGPT 搜索和 Copilot 用的是 Bing 的索引 | 自动 |
| Google Search Console：添加 kb. 资源并提交 sitemap | 进入 Google 的索引，Gemini 和 AI Overviews 会用到 | **Chuqi** 用她的 Google 账号操作 |
| 官网页脚加「Knowledge base」链接，并在官网的 Organization 结构化数据里加 sameAs 指向知识库 | 让爬虫从官网顺着找到知识库，也确认这是官方站点 | 我来改主题，**需要 Chuqi 同意** |
| 在 Instagram 和 Facebook 简介里写官网链接 | 同一个品牌在各处写的网址一致 | **Chuqi** |
