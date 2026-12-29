# 全球新闻站 · 信息差日报

5 个板块看全球，每小时自动同步权威媒体官方 RSS；「信息差」专栏专门收集大众不知道的前沿机会（新政策、福利渠道、前沿技术），每条写清谁能用、去哪申领、何时截止。

**板块**：信息差 / 科技与科学 / 世界与经济 / 社会与生活 / 中国与亚太
**功能**：板块筛选（筛选后编号从 1 重排，全部视图用全局序号）、地区（洲别）筛选、30 秒速览、搜索、来源等级与发布时间标注。

## 保留规则

每条新闻保留一个月：同步脚本每次运行时删除发布时间超过 30 天的条目；无发布时间的按首次抓取时间（`first_seen`）计。信息差条目同样 30 天，过期机会自动下架。

## 架构

```
GitHub Actions（每小时 cron）
        │  scripts/fetch_news.py（仅 Python 标准库）
        ▼
权威媒体官方 RSS ──► 去重 / 5板块分类 / 地区粗分 / 来源等级 / 30天清理
        │                ▲
        │        data/info-gap.json（信息差专栏，每日人工/AI 同步真实条目）
        ▼
   data/news.json ──► index.html（单文件前端，fetch 同源数据）
        │
   GitHub Pages 静态托管，打开即最新一小时全球新闻
```

抓取失败时保留旧数据，绝不清空；数据有变化才提交。

## 数据来源（官方 RSS，2026-12-29 实测可达）

BBC News（世界/商业/科技/科学环境/健康/文娱）、BBC 中文、Al Jazeera、DW 德国之声（英/中文）、NPR、The Guardian（世界/科技/科学/文化）、Ars Technica、The Verge、The New York Times（世界/科技）、South China Morning Post。

实测不可达已剔除：AP（403）、France24（403）、Reuters（404）。

## 信息差数据格式（data/info-gap.json）

JSON 数组，每条示例：

```json
[{
  "title": "标题",
  "summary": "摘要",
  "url": "https://原文链接",
  "source": "来源媒体名",
  "region": "亚洲",
  "published_at": "2026-12-29T00:00:00+00:00",
  "opportunity": "谁能用、去哪申领、何时截止；原文未写清则注明以原文为准",
  "why_it_matters": "为什么重要（一句话）"
}]
```

## 本地运行

```bash
python3 scripts/fetch_news.py          # 抓取生成 data/news.json
python3 -m http.server 8000            # 打开 http://localhost:8000
```

## 部署 GitHub Pages

1. 把本目录推到 GitHub 仓库（公开）。
2. 仓库 Settings → Pages → Source 选 `Deploy from a branch`，分支 `main`、目录 `/ (root)`。
3. Settings → Actions → General → Workflow permissions 选 `Read and write permissions`。
4. Actions 页手动运行一次「每小时同步全球新闻」验证，之后每小时自动同步。

## 免责声明

新闻标题与摘要来自各媒体官方 RSS，由 AI 辅助整理分类；原文版权归原媒体所有，本站仅做聚合索引并链接原文。信息差机会点以原文为准，申领前请核对官方要求与截止时间。
