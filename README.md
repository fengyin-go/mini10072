# 消毒供应追溯台

消毒供应中心围绕器械包安排清洗、灭菌与发放，临床使用要凭确认过的灭菌记录追溯。

界面使用 React + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 React + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8090/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5263/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8090`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 器械包 | `pack` | 器械包 | 器械包编号、包名称、所属科室 |
| 科室台账 | `dept` | 科室 | 科室编号、科室名称、所在楼层 |
| 清洗记录 | `wash` | 清洗记录 | 清洗编号、器械包编号、清洗方式 |
| 灭菌批次 | `steril` | 灭菌批次 | 批次编号、器械包编号、灭菌方式 |
| 灭菌监测 | `indicator` | 监测记录 | 监测编号、批次编号、监测方式 |
| 发放单 | `issue` | 发放单 | 发放单号、器械包编号、领用科室 |
| 临床使用 | `use` | 使用记录 | 使用编号、器械包编号、使用科室 |
| 召回单 | `recall` | 召回单 | 召回单号、批次编号、召回原因 |
| 灭菌设备 | `device` | 灭菌设备 | 设备编号、设备名称、设备型号 |
| 器械档案 | `instrument` | 器械 | 器械编号、器械名称、器械类别 |
| 器械检修 | `repair` | 检修单 | 检修单号、器械编号、检修原因 |
| 申领单 | `request` | 申领单 | 申领单号、申领科室、器械包编号 |
| 班次交接 | `shift` | 班次交接单 | 交接单号、班次名称、交班人 |
| 质量抽检 | `quality` | 抽检单 | 抽检单号、批次编号、抽检项目 |
| 追溯报告 | `report` | 报告 | 报告编号、器械包编号、报告类型 |
| 审计记录 | `audit` | 审计记录 | 审计编号、操作对象、操作类型 |
| 灭菌追溯 | `trace` | 追溯记录 | 追溯编号、器械包编号、批次编号 |
| 效期提醒 | `expiry` | 效期记录 | 提醒编号、器械包编号、失效日期 |
| 存放位置 | `slot` | 存放位 | 位置编号、存放区、层架号 |
| 发放交接 | `handover` | 发放交接单 | 交接单号、发放单号、交出方 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
