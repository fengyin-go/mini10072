"""器械档案领域服务：标记待检修会开出检修单，报废器械要把所属器械包的器械数量减下来。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, bump, draft, reject, text_of
from app.store import store


class InstrumentService(BaseModuleService):
    MODULE = "instrument"
    ENTITY = "器械"
    LIST_FIELDS = ["器械编号", "器械名称", "器械类别", "所属器械包", "购入日期", "备注"]
    DETAIL_FIELDS = ["报废原因"]
    REQUIRED_FIELDS = ["器械编号", "器械名称", "器械类别", "所属器械包"]
    STATUS_ORDER = ["在用", "待检修", "已报废"]
    ACTION_RULES = {"标记待检修": "待检修", "报废器械": "已报废"}
    TRANSITIONS = {
        "标记待检修": ["在用"],
        "报废器械": ["在用", "待检修"],
    }
    NEGATIVE_ACTIONS = ["报废器械"]
    CLOSED_STATUSES = ["已报废"]
    LINKS = [
        {"label": "所属器械包", "module": "pack", "field": "器械包编号"},
        {"label": "器械检修单", "module": "repair", "field": "器械编号"},
    ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "器械编号")
        pack_code = text_of(entry, "所属器械包")
        pack = store.find_by("pack", "器械包编号", pack_code)
        if pack is None:
            reject(f"器械 {code} 所属的器械包 {pack_code} 不存在")
        if action == "标记待检修":
            if pack["status"] == "已发放":
                reject(f"器械包 {pack_code} 正在临床使用，回收后才能标记待检修")
            reason = str(values.get("检修原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"器械 {code} 标记待检修时必须写明检修原因")
            open_orders = [row for row in store.where("repair", 器械编号=code)
                           if row["status"] in ("待检修", "检修中")]
            if open_orders:
                reject(f"器械 {code} 已经有未结束的检修单 {open_orders[0]['检修单号']}，不要重复标记")
            store.append("repair", draft(
                "待检修",
                检修单号=f"REP-{store.next_id('repair'):04d}",
                器械编号=code,
                检修原因=reason,
                检修结论="",
                检修人=operator or "",
                备注=f"由器械 {code} 标记待检修生成",
                完成时间="",
            ))
        elif action == "报废器械":
            running = [row for row in store.where("repair", 器械编号=code)
                       if row["status"] == "检修中"]
            if running:
                reject(f"器械 {code} 的检修单 {running[0]['检修单号']} 还在处理中，请走检修单的判定报废")
            reason = str(values.get("报废原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"器械 {code} 报废时必须写明报废原因")
            entry["报废原因"] = reason
            quantity = as_int(pack.get("器械数量")) - 1
            pack["器械数量"] = max(0, quantity)
            pack["abnormal"] = quantity <= 0
            bump(pack)

    def after_create(self, entry, snapshot) -> None:
        entry["报废原因"] = ""

    def related(self, entry) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        pack = store.find_by("pack", "器械包编号", text_of(entry, "所属器械包"))
        if pack is not None:
            result.append({
                "module": "pack",
                "label": f"器械包 {pack['器械包编号']}",
                "id": pack["id"],
                "status": pack["status"],
                "summary": f"{pack['包名称']}，器械数量 {as_int(pack.get('器械数量'))}",
            })
        for row in store.where("repair", 器械编号=text_of(entry, "器械编号")):
            result.append({
                "module": "repair",
                "label": f"检修单 {row['检修单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"{row['检修原因']}，结论 {row['检修结论'] or '未出'}",
            })
        return result
