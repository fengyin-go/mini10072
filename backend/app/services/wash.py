"""清洗记录领域服务：清洗时长必须达到该方式的最低时长，作废清洗要把器械包退回待清洗。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, bump, reject, text_of, today
from app.store import store

WASH_METHODS = {"手工清洗": 20, "超声清洗": 30, "喷淋清洗": 35}


class WashService(BaseModuleService):
    MODULE = "wash"
    ENTITY = "清洗记录"
    LIST_FIELDS = ["清洗编号", "器械包编号", "清洗方式", "清洗时长", "操作人", "备注"]
    DETAIL_FIELDS = ["完成时间"]
    REQUIRED_FIELDS = ["清洗编号", "器械包编号", "清洗方式"]
    NUMERIC_FIELDS = ["清洗时长"]
    STATUS_ORDER = ["待清洗", "清洗中", "已完成", "已作废"]
    ACTION_RULES = {"开始清洗": "清洗中", "完成清洗": "已完成", "作废清洗": "已作废"}
    TRANSITIONS = {
        "开始清洗": ["待清洗"],
        "完成清洗": ["清洗中"],
        "作废清洗": ["待清洗", "清洗中"],
    }
    NEGATIVE_ACTIONS = ["作废清洗"]
    CLOSED_STATUSES = ["已完成", "已作废"]
    LINKS = [{"label": "被清洗的器械包", "module": "pack", "field": "器械包编号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "清洗编号")
        pack_code = text_of(entry, "器械包编号")
        pack = store.find_by("pack", "器械包编号", pack_code)
        if pack is None:
            reject(f"清洗记录 {code} 指向的器械包 {pack_code} 不存在")
        method = text_of(entry, "清洗方式")
        if method not in WASH_METHODS:
            reject(f"清洗记录 {code} 的清洗方式 {method or '空'} 不在可执行的清洗方式里")
        if action == "开始清洗":
            if pack["status"] not in ("待清洗", "清洗中"):
                reject(f"器械包 {pack_code} 当前是「{pack['status']}」，只有待清洗或清洗中才能开始清洗")
            if not text_of(entry, "操作人") and not operator:
                reject(f"清洗记录 {code} 开始清洗时必须留下操作人")
            if operator:
                entry["操作人"] = operator
            pack["清洗已完成"] = False
            pack["status"] = "清洗中"
            pack["pending"] = True
            bump(pack)
        elif action == "完成清洗":
            minimum = WASH_METHODS[method]
            minutes = as_int(values.get("清洗时长") or entry.get("清洗时长"))
            if minutes < minimum:
                reject(f"清洗记录 {code} 的清洗时长 {minutes} 分钟低于{method}的最低 {minimum} 分钟")
            entry["清洗时长"] = minutes
            entry["完成时间"] = str(values.get("完成时间") or today()).strip()
            pack["清洗已完成"] = True
            bump(pack)
        elif action == "作废清洗":
            running = [row for row in store.where("steril", 器械包编号=pack_code)
                       if row["status"] in ("灭菌中", "已灭菌")]
            if running:
                reject(f"器械包 {pack_code} 已经进入灭菌批次 {running[0]['批次编号']}，清洗记录 {code} 不能作废")
            entry["完成时间"] = ""
            pack["清洗已完成"] = False
            pack["status"] = "待清洗"
            pack["pending"] = True
            bump(pack)

    def after_create(self, entry, snapshot) -> None:
        entry["完成时间"] = ""

    def related(self, entry) -> list[dict[str, Any]]:
        pack = store.find_by("pack", "器械包编号", text_of(entry, "器械包编号"))
        if pack is None:
            return []
        return [{
            "module": "pack",
            "label": f"器械包 {pack['器械包编号']}",
            "id": pack["id"],
            "status": pack["status"],
            "summary": f"{pack['包名称']}，所属科室 {pack['所属科室']}",
        }]
