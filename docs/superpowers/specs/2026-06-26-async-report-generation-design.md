# 异步报告生成 + 进度提示 + Agent 并发 — 设计文档

- 日期:2026-06-26
- 背景:接入真实 LLM(GLM)后,单次调用 >2 分钟 × 12 agent 串行 = 20–40 分钟。`/generate`
  接口同步阻塞,浏览器请求超时 → "点了没反应、内容不出来"。

## 目标

1. **异步生成**:`/generate` 立即返回(状态 `generating`),生成在后台跑,前端轮询。
2. **逐 agent 进度**:复用已持久化的 `ResearchAgentRun.status`,无需数据库迁移。
3. **Agent 并发**:把 pipeline 的 `synchronous=True` 改成并发(代码已实现 ThreadPoolExecutor),
   生成从 ~30 分钟压到几分钟。

## 决策(已确认)

- 后台机制:**FastAPI BackgroundTasks**(同进程后台线程,KISS,无新基建)。
- 进度粒度:**逐 agent**(已完成 X/12,正在跑哪些)。
- 并发:**本轮开启**。

## 关键约束 / 安全性

- `runner` 闭包只做 LLM 调用 + 构造**游离的** `ResearchAgentOutput`(不碰 `ctx.s`),
  并发(ThreadPoolExecutor)对 session 安全;session 写操作只发生在 orchestrator 主线程。
- 现有 350+ 测试保持绿;`generate_report` 新增参数默认值必须保持旧行为。
- 后台任务必须用**测试同一个 engine**:新增 `get_engine` 依赖,测试里 override 成 pytest 引擎。
- 进度要可见 → 长事务里必须**增量提交**:orchestrator 每个 agent 完成后可选 `commit`。

## 架构

### 后端

**1. 增量提交进度(orchestrator + pipeline)**
- `run_agent_orchestration(..., commit_each: bool = False)`:为 True 时,每个 agent 完成后
  `s.commit()`,使 `ResearchAgentRun.status` 对轮询可见。
- `_run_agent_batch(..., after_each: Callable[[], None] | None = None)`:每个 agent 完成
  (同步路径 `_run_one` 之后、并发路径 `as_completed` 循环里)调用 `after_each()`。
  `run_agent_orchestration` 在 `commit_each` 为真时把 `after_each = s.commit` 传下去。
- 并发:`run_agent_orchestration(..., synchronous: bool)` 已支持;pipeline 改为从 ctx 读取。

**2. 透传开关(generate_report → pipeline）**
- `generate_report(..., commit_progress: bool = False, concurrent: bool = False)`。
- `PipelineContext` 增加 `commit_progress`、`concurrent` 字段。
- `agent_stage` 调用 `run_agent_orchestration(..., synchronous=not ctx.concurrent,
  commit_each=ctx.commit_progress)`。
- 默认 `commit_progress=False, concurrent=False` → 旧行为不变(测试/CLI 不受影响)。

**3. 后台任务(web)**
- 新函数 `run_report_generation(engine, report_id, user_notes)`(放 `web/research_tasks.py`):
  用 `Session(engine, expire_on_commit=False)` 跑 `generate_report(..., commit_progress=True,
  concurrent=True)`,成功 commit;异常 rollback 后把 `status="failed"`、`error` 写入并 commit。
  `expire_on_commit=False` 避免长流程里多次 commit 触发反复 reload。

**4. 接口改造(api.py)**
- 新依赖 `get_engine() -> Engine`(返回 `_get_engine()`,测试可 override)。
- `POST /reports/{id}/generate`:查不到 404;否则 `status="generating"`、`error=None`、`flush`
  (get_session 在返回后提交),`background.add_task(run_report_generation, engine, id, notes)`,
  立即返回当前(generating)报告。
- 新增 `GET /reports/{id}/status` → `{status, progress: {completed, total, running}}`:
  - `total = len(report.agent_runs)`(orchestrator 一开始就建好 pending 行)
  - `completed = #{run.status in (completed, failed)}`
  - `running = [AGENT_REGISTRY[k].display_name for run k where status == running]`
  - 进度计算抽成纯函数 `compute_report_progress(report) -> dict` 便于单测。

### 前端(ResearchReportDetail.vue + api.js）

- `api.getResearchReportStatus(id)` → `GET /research/reports/{id}/status`。
- `generateReport()`:POST 立即返回(generating)→ 设 `report.status='generating'` → 启动轮询。
- 轮询:每 3s 调 status;展示"生成中…已完成 {completed}/{total}" + 正在跑的 agent 名;
  状态变 `ready`/`failed` → 停轮询、`loadReport()` 拉完整详情渲染。
- `onUnmounted` 清理定时器;`generating` 期间禁用按钮。

## 测试(TDD)

- 后端:
  - `compute_report_progress`:不同 agent_run 状态 → 正确的 completed/total/running。
  - orchestrator `commit_each=True`:每个 agent 后 commit 被调用(用假 session 计数 / spy)。
  - 并发安全:`synchronous=False` 下所有 agent 都产出、无异常(FakeAIClient,多 agent)。
  - 接口:`POST /generate` 立即返回 `status=="generating"`;TestClient 同步跑完后台任务后,
    `GET /reports/{id}` 为 `ready`;`GET /status` 返回 progress 结构。
  - conftest `client` fixture override `get_engine` 成测试引擎。
  - 更新 `test_research_e2e` happy path:POST 之后改为 GET 断言 ready。
- 前端:更新 vitest——mock `getResearchReportStatus`,验证轮询→渲染、进度文案。

## 验收

- `uv run pytest --ignore=tests/health` 全绿;`uv run ruff check` 改动文件通过;前端 `npm test` 绿。
- 真机:点生成 → 立即出现"生成中 X/12" → 几分钟后自动渲染真实报告。
