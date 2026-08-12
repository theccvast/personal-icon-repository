# 决策记录：数据库并发治理与 WAL

> 状态：已确认并执行（2026-08-12 用户审阅后拍板执行；实现完成，代码改动未暂存，待审阅）。
> 关联：PRD 8.5.3（发布提交）、11 章（SQLite/Schema）；Schema v9。
> 撤回与替换：无（新增决策）。

## 背景

- 现场故障：用户添加 `dashboard-icons`（`L_5200ab89`），第一次同步在 `parse_tree` 阶段因网络中断失败（`sync_record id=2`）；点击「立即同步」重试后一路运行到「发布中」，在最终提交事务内报 `sqlite3.OperationalError: database is locked`，整个提交回滚，写 `failed` `sync_record` 与 `sync_failed` 通知（`sync_record id=3`、`notification id=2`）。
- 根因（已定位并复现）：`trim_sync_records` 在统一写事务内通过 `read_settings(paths)` **新开第二个数据库连接**读取 `settings`。大提交事务（数百图标 × icon/icon_location 两表 + 多个索引页）写量超过 SQLite 默认 page cache（`cache_size=-2000` 即 2MB）时触发 **cache spill**，写锁从 RESERVED 升级为 **EXCLUSIVE** 并保持到事务结束；此时第二连接的 `SELECT` 需要 SHARED 锁，被**自己事务**的锁挡住，且连接未设 `busy_timeout`（默认 0）→ 立即报 `database is locked`。异常使整个提交回滚，失败路径（原事务已回滚、锁已释放）反而写入成功。
- 证据：真实库副本上模拟提交，`n=547`、`1500` 行时第二连接读取正常，`n=4000` 行时精确复现 `database is locked`；pytest 仅 1~3 个图标，永不触发；HD-Icons 547 图标恰好未超阈值。
- 用户确认采用完整数据库并发治理方案，不做针对单一规模的修补。

## 决策内容

1. **事务内统一连接（修复自锁）**：进入事务后，与该事务相关的数据库操作一律复用传入的 `conn`，禁止重新开连接。`trim_sync_records` 改为用传入 `conn` 直接读取 `sync_record_retention_limit`（与 `notifications._trim` 的既有写法一致），不再经 `read_settings(paths)` 新开连接；`insert_sync_record`、`insert_terminal_record` 两条路径同时受益。此条同时立为事务规范，防止同类问题再次出现。
2. **连接层 `busy_timeout`**：`db.connect()` 统一设置 `PRAGMA busy_timeout = 5000`（连接级，每次连接生效），兜底两个正常写操作并发撞车（如同步启动 `_touch_sync_attempt`、发布事务与调度写入重叠）。对本次自锁无效，必须与第 1 条配合。
3. **启用 WAL**：`schema.initialize()` 设置 `PRAGMA journal_mode = WAL`（库文件持久属性，对全新库与既有 v9 库启动时生效）。不 bump `SCHEMA_VERSION`（不改变表结构）。WAL 允许读者与写者并行，大提交不再阻塞前端读取。
4. **WAL 兜底三层**：
   - 启动兜底：`schema.initialize()` 末尾执行一次 `PRAGMA wal_checkpoint(TRUNCATE)`，回收上次运行残留的 WAL（容忍 busy）。
   - 显式声明：`db.connect()` 显式设置 `PRAGMA wal_autocheckpoint = 1000`，不依赖隐式默认。
   - 运行中兜底：统一写事务 `transaction()` **成功提交后**检查 `-wal` 文件大小，超过 **64MB** 才执行一次 `PRAGMA wal_checkpoint(TRUNCATE)`（容忍 busy，busy 时跳过、下个写事务再试）。检查点选在写事务后：WAL 只在写事务期间增长，写后检查与增长因果对齐，无需额外定时器或线程，也不依赖同步调度循环。实施前核实所有业务写均经过 `transaction()`，如有裸连接写先归拢到统一入口。
5. **单写入秩序（发布全局锁）**：`engine.py` 首次/增量同步的**最终数据库提交事务**外包进程内全局锁（模块级 `threading.Lock`）；文件发布仍按 `library_lock` 库粒度并行，仅 DB 提交串行。锁顺序固定为「先 `library_lock.write()` 后全局发布锁」，避免死锁。失败路径的短写（terminal record、通知）不进队列，靠 `busy_timeout` 兜底。
6. **备份/恢复脚本化（测试工具，非产品功能）**：`app/tests/web/backup_instance.py`、`app/tests/web/restore_instance.py`：
   - 备份：先对 DB 执行 `PRAGMA wal_checkpoint(TRUNCATE)`，再整体复制 `config/` + `icons/` 到备份目录。
   - 恢复：先把当前实例目录挪到 `.polluted-<时间戳>` 保留现场，再从备份复制回来。
   - 前提：服务已停止。脚本须实测一轮（备份 → 改动数据 → 恢复 → 校验库状态/图标数/同步状态一致）纳入验证流程，避免 WAL 状态下粗暴复制丢数据。

## 影响范围（实现时）

- 后端：`sync/records.py`（trim 复用 conn）、`transactions.py`（写后 WAL 检查）、`db.py`（`busy_timeout`、`wal_autocheckpoint`）、`schema.py`（WAL、启动 checkpoint）、`sync/engine.py`（发布全局锁）。
- 测试工具：`app/tests/web/backup_instance.py`、`app/tests/web/restore_instance.py`。
- 测试：新增「事务内读 settings 不锁」回归用例（调小 `cache_size` 快速触发 spill）；全量 pytest；Playwright e2e/interactions/perf；真实大库同步验证（`dashboard-icons` 重试或本地大 git 源）；备份/恢复脚本实测。
- 文档：本决策记录；`docs/工作前情提要/2026-08-12.md` 状态同步（按前情提要规则）。
