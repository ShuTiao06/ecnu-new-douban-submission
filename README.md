# 新豆瓣：PostgreSQL 课程项目（公开提交快照）

本仓库是课程项目开发版本的独立公开快照；原开发仓库及其历史保持私有。项目使用 OpenAI Codex，真实使用过程、提示和修改见 docs/AI使用记录.md。

## 数据

`data/works.json` 包含公开电影事实元数据及项目生成的简介；全部评论是明确标注的合成演示文本，不是来源用户原文。私有开发版本曾使用四个正常浏览器保存的真实豆瓣页面验证解析与导入；直接 HTTP 请求遇到验证页。公开版不含原始网页、来源短评或私人报告。

## 启动

需要 Python 3.10+ 和 PostgreSQL 14+。请使用专用空数据库：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
createdb -U postgres new_douban
psql -U postgres -d new_douban -f schema.sql
$env:DATABASE_URL = 'postgresql://postgres@127.0.0.1:5432/new_douban'
# 在本机安全地设置 PGPASSWORD，或使用 PostgreSQL 的 pgpass 文件；不要提交密码
$env:SECRET_KEY = '仅本机使用的随机字符串'
python scripts/import_data.py
python app.py
```

打开 http://127.0.0.1:5000/。如设置了 `PGPASSWORD`，退出后从当前终端清除该环境变量。请勿将密码提交到仓库。

## 测试与设计

建立独立的空测试数据库，执行 schema.sql，配置 TEST_DATABASE_URL 和认证后运行 `python -m unittest discover -s tests -v`。原始页面未公开，相关可选测试会跳过。数据库关系、约束、统计及接口分别见 docs/数据库设计.md 和 docs/接口文档.md；历史测试记录与公开版验证结果在 docs/测试记录.md。

公开快照已在独立临时 PostgreSQL 14 集群中实际验证：两次导入后为 12 部作品、15 标签、12 条合成短评和 34 条作品标签关系；18 项自动测试中 14 项通过、4 项因未分发原始网页而跳过。真实 HTTP 首页、组合搜索和详情查询通过。详见 docs/测试记录.md 和 docs/公开版验收输出.txt。

## 真实数据的受控评阅

公开仓库只提供合成短评。课程报告已准备真实来源数据附录和内嵌机器可读附件，供通过课程平台评阅；采集范围及隐私说明见 `docs/真实数据评阅说明.md`。这不表示报告已经提交。
