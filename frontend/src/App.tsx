import { NavLink, Route, Routes } from 'react-router-dom'

import Overview from './views/Overview'
import WorkbenchRoute from './views/WorkbenchRoute'

const navItems = [{ label: "运营概览", path: "/" }, { label: "器械包", path: "/pack" }, { label: "科室台账", path: "/dept" }, { label: "清洗记录", path: "/wash" }, { label: "灭菌批次", path: "/steril" }, { label: "灭菌监测", path: "/indicator" }, { label: "发放单", path: "/issue" }, { label: "临床使用", path: "/use" }, { label: "召回单", path: "/recall" }, { label: "灭菌设备", path: "/device" }, { label: "器械档案", path: "/instrument" }, { label: "器械检修", path: "/repair" }, { label: "申领单", path: "/request" }, { label: "班次交接", path: "/shift" }, { label: "质量抽检", path: "/quality" }, { label: "追溯报告", path: "/report" }, { label: "审计记录", path: "/audit" }, { label: "灭菌追溯", path: "/trace" }, { label: "效期提醒", path: "/expiry" }, { label: "存放位置", path: "/slot" }, { label: "发放交接", path: "/handover" }]

export default function App() {

  return (
    <div className="app-shell">
      <aside className="app-side">
        <h1 className="app-title">消毒供应追溯台</h1>
        <nav className="nav-list">
          {navItems.map((item) => (
            <NavLink end key={item.path} to={item.path} className="nav-item">
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="app-main">
        <header className="app-head">
          <span className="head-desc">消毒供应中心围绕器械包安排清洗、灭菌与发放，临床使用要凭确认过的灭菌记录追溯。</span>
        </header>
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/:moduleKey" element={<WorkbenchRoute />} />
        </Routes>
      </main>
    </div>
  )
}
