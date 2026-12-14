"""器械检修领域服务：修复会把器械放回在用，判定报废要同步器械档案和所属器械包的数量。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, bump, draft, reject, text_of, today
from app.store import store


class RepairService(BaseModuleService):
    MODULE = "repair"
    ENTITY = "检修单"
    LIST_FIELDS = ["检修单号", "器械编号", "检修原因", "检修结论", "检修人", "备注"]
    DETAIL_FIELDS = ["完成时间"]
    REQUIRED_FIELDS = ["检修单号", "器械编号", "检修原因"]
    STATUS_ORDER = ["待检修", "检修中", "已修复", "已报废"]
    ACTION_RULES = {"开始检修": "检修中", "完成修复": "已修复", "判定报废": "已报废"}
    TRANSITIONS = {
        "开始检修": ["待检修"],
        "完成修复": ["检修中"],
        "判定报废": ["检修中"],
    }
    NEGATIVE_ACTIONS = ["判定报废"]
    CLOSED_STATUSES = ["已修复", "已报废"]
    LINKS = [{"label": "被检修的器械", "module": "instrument", "field": "器械编号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "检修单号")
        instrument_code = text_of(entry, "器械编号")
        instrument = store.find_by("instrument", "器械编号", instrument_code)
        if instrument is None:
            reject(f"检修单 {code} 指向的器械 {instrument_code} 不存在")
        if action == "开始检修":
            if instrument["status"] != "待检修":
                reject(f"器械 {instrument_code} 当前是「{instrument['status']}」，只有待检修才能开始检修")
            entry["检修人"] = operator or text_of(entry, "检修人")
        elif action in ("完成修复", "判定报废"):
            conclusion = str(values.get("检修结论") or text_of(entry, "检修结论")).strip()
            if not conclusion:
                reject(f"检修单 {code} 结束时必须写明检修结论")
            entry["检修结论"] = conclusion
            entry["完成时间"] = str(values.get("完成时间") or today()).strip()
            if action == "完成修复":
                instrument["status"] = "在用"
                instrument["pending"] = False
                instrument["abnormal"] = False
            else:
                instrument["status"] = "已报废"
                instrument["pending"] = False
                instrument["abnormal"] = True
                instrument["报废原因"] = conclusion
                pack = store.find_by("pack", "器械包编号", text_of(instrument, "所属器械包"))
                if pack is not None:
                    pack["器械数量"] = max(0, as_int(pack.get("器械数量")) - 1)
                    pack["abnormal"] = as_int(pack.get("器械数量")) <= 0
                    bump(pack)
                store.append("audit", draft(
                    "待归档",
                    审计编号=f"AUD-{store.next_id('audit'):04d}",
                    操作对象=instrument_code,
                    操作类型="判定报废",
                    操作人=operator or text_of(entry, "检修人"),
                    操作时间=today(),
                    备注=f"检修单 {code} 判定报废：{conclusion}",
                    作废原因="",
                ))
            bump(instrument)

    def after_create(self, entry, snapshot) -> None:
        entry["完成时间"] = ""

    def related(self, entry) -> list[dict[str, Any]]:
        instrument = store.find_by("instrument", "器械编号", text_of(entry, "器械编号"))
        if instrument is None:
            return []
        return [{
            "module": "instrument",
            "label": f"器械 {instrument['器械编号']}",
            "id": instrument["id"],
            "status": instrument["status"],
            "summary": f"{instrument['器械名称']}，所属器械包 {instrument['所属器械包']}",
        }]
