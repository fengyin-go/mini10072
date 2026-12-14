"""效期提醒领域服务：延期必须给出更晚的失效日期，处理为重新灭菌时要把器械包退回待清洗。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, bump, reject, text_of
from app.store import store

HANDLE_WAYS = ("重新灭菌", "继续使用", "退回发放")


class ExpiryService(BaseModuleService):
    MODULE = "expiry"
    ENTITY = "效期记录"
    LIST_FIELDS = ["提醒编号", "器械包编号", "失效日期", "提醒状态", "责任人", "备注"]
    DETAIL_FIELDS = ["延期日期", "延期原因", "处理方式"]
    REQUIRED_FIELDS = ["提醒编号", "器械包编号", "失效日期"]
    STATUS_ORDER = ["待处理", "已处理", "已延期", "已作废"]
    ACTION_RULES = {"处理提醒": "已处理", "登记延期": "已延期", "作废提醒": "已作废"}
    TRANSITIONS = {
        "处理提醒": ["待处理", "已延期"],
        "登记延期": ["待处理"],
        "作废提醒": ["待处理", "已延期"],
    }
    NEGATIVE_ACTIONS = ["作废提醒"]
    CLOSED_STATUSES = ["已处理", "已作废"]
    LINKS = [{"label": "到期的器械包", "module": "pack", "field": "器械包编号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "提醒编号")
        pack_code = text_of(entry, "器械包编号")
        pack = store.find_by("pack", "器械包编号", pack_code)
        if pack is None:
            reject(f"效期记录 {code} 指向的器械包 {pack_code} 不存在")
        if action == "处理提醒":
            way = str(values.get("处理方式") or text_of(entry, "处理方式")).strip()
            if way not in HANDLE_WAYS:
                reject(f"效期记录 {code} 处理提醒时必须写明处理方式：{'、'.join(HANDLE_WAYS)}")
            entry["处理方式"] = way
            if way == "重新灭菌":
                if pack["status"] == "已发放":
                    reject(f"器械包 {pack_code} 正在临床使用，回收后才能重新灭菌")
                pack["status"] = "待清洗"
                pack["pending"] = True
                pack["清洗已完成"] = False
                bump(pack)
                trace = store.find_by("trace", "器械包编号", pack_code)
                if trace is not None and trace["status"] == "已生成":
                    trace["status"] = "已作废"
                    trace["pending"] = False
                    trace["abnormal"] = True
                    bump(trace)
        elif action == "登记延期":
            new_date = str(values.get("延期日期") or text_of(entry, "延期日期")).strip()
            if not new_date:
                reject(f"效期记录 {code} 登记延期时必须给出延期后的失效日期")
            if new_date <= text_of(entry, "失效日期"):
                reject(f"效期记录 {code} 的延期日期 {new_date} 必须晚于原失效日期 {text_of(entry, '失效日期')}")
            reason = str(values.get("延期原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"效期记录 {code} 登记延期时必须写明延期原因")
            entry["延期日期"] = new_date
            entry["延期原因"] = reason
            entry["失效日期"] = new_date
            entry["提醒状态"] = "已延期"
        elif action == "作废提醒":
            reason = str(values.get("备注") or values.get("作废原因") or "").strip()
            if not reason:
                reject(f"效期记录 {code} 作废时必须写明原因")
            entry["备注"] = reason

    def after_create(self, entry, snapshot) -> None:
        for field in ("延期日期", "延期原因", "处理方式"):
            entry.setdefault(field, "")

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
