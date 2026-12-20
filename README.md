# find_memes

一个零第三方依赖的 Python 自动化脚本：按分类搜集全网热门梗图，并通过 GitHub Issue 定时推送给你。

## 功能特点

- **多主题覆盖**：默认涵盖中文（`China_irl`、`ChineseMemes`、`Asia_irl`）、国际热门（`memes`、`dankmemes`、`me_irl`）、技术与程序员（`ProgrammerHumor`、`programmingmemes`、`sciencememes`）、社会（`facepalm`、`clevercomebacks`）、政治与历史（`PoliticalHumor`、`historymemes`）。
- **自动去重与过滤**：本地通过 `history.json` 记录已推送的梗图，支持过滤 NSFW/剧透内容及最低点赞数筛选。
- **零外部依赖**：仅使用 Python 标准库，无需 `pip install`。
- **支持本地定时推送**：附带 Windows 定时任务注册脚本 `setup_schedule.ps1`。

## 快速开始

### 1. 准备 GitHub Token

在 GitHub 生成一个 Personal Access Token (Fine-grained token)：
- **Repository access**：选择 `illytr22/find_memes`
- **Permissions -> Repository permissions -> Issues**：设为 `Read and write`

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，填入你的 Token：

```powershell
Copy-Item .env.example .env
```

编辑 `.env`：

```env
GITHUB_TOKEN=github_pat_xxxxxxxxxxxx
GITHUB_REPO=illytr22/find_memes
```

### 3. 预览与运行

先用 `--dry-run` 预览抓到的梗图（不会创建 Issue，也不会写入去重历史）：

```powershell
python find_memes.py --dry-run
```

确认无误后正式推送一条 Issue：

```powershell
python find_memes.py
```

也可以按需指定分类或数量：

```powershell
python find_memes.py --categories 中文 技术与程序员 --limit 2 --dry-run
```

### 4. 设置本地每日定时推送（Windows）

在 PowerShell 中运行（默认每天 09:00 自动执行）：

```powershell
.\setup_schedule.ps1 -Time "09:00"
```

## 自定义来源

编辑 `config.json` 中的 `categories`、`per_category_limit`、`min_upvotes` 等字段即可增减板块或调整推送数量。

## 推送代码到 GitHub

```powershell
git add .
git commit -m "feat: add meme collector and GitHub Issue pusher"
git branch -M main
git push -u origin main
```
