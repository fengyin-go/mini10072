"""科室台账领域服务：停用科室要看归属器械包和未结申领，启用科室要留下能联系上的负责人。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, reject, text_of
from app.store import store

PHONE_DIGITS = 11


class DeptService(BaseModuleService):
    MODULE = "dept"
    ENTITY = "科室"
    LIST_FIELDS = ["科室编号", "科室名称", "所在楼层", "负责人", "联系方式", "备注"]
    DETAIL_FIELDS = ["停用原因"]
    REQUIRED_FIELDS = ["科室编号", "科室名称", "所在楼层", "负责人"]
    STATUS_ORDER = ["待启用", "已启用", "已停用"]
    ACTION_RULES = {"启用科室": "已启用", "停用科室": "已停用"}
    TRANSITIONS = {
        "启用科室": ["待启用", "已停用"],
        "停用科室": ["已启用"],
    }
    NEGATIVE_ACTIONS = ["停用科室"]
    CLOSED_STATUSES = ["已停用"]
    LINKS = [
        {"label": "归属器械包", "module": "pack", "field": "所属科室"},
        {"label": "科室申领单", "module": "request", "field": "申领科室"},
    ]

    def packs_of(self, entry: dict[str, Any]) -> list[dict[str, Any]]:
        names = (text_of(entry, "科室名称"), text_of(entry, "科室编号"))
        return [row for row in store.rows("pack") if text_of(row, "所属科室") in names]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        name = text_of(entry, "科室名称")
        if action == "启用科室":
            phone = text_of(entry, "联系方式")
            if len(phone) != PHONE_DIGITS or not phone.isdigit():
                reject(f"科室 {name} 的联系方式必须是 {PHONE_DIGITS} 位数字，否则启用后联系不上负责人")
            if not text_of(entry, "所在楼层"):
                reject(f"科室 {name} 没有填写所在楼层，启用后无法安排发放路线")
            entry["停用原因"] = ""
        elif action == "停用科室":
            circulating = [row for row in self.packs_of(entry)
                          if row["status"] in ("清洗中", "已灭菌", "已发放")]
            if circulating:
                codes = "、".join(row["器械包编号"] for row in circulating[:3])
                reject(f"科室 {name} 还有 {len(circulating)} 个在流转的器械包（{codes}），不能停用")
            waiting = [row for row in store.where("request", 申领科室=name)
                       if row["status"] == "待审核"]
            if waiting:
                reject(f"科室 {name} 还有 {len(waiting)} 张待审核申领单，不能停用")
            reason = str(values.get("停用原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"科室 {name} 停用时必须写明停用原因")
            entry["停用原因"] = reason

    def after_create(self, entry, snapshot) -> None:
        entry["停用原因"] = ""

    def related(self, entry) -> list[dict[str, Any]]:
        name = text_of(entry, "科室名称")
        result: list[dict[str, Any]] = []
        for row in self.packs_of(entry):
            result.append({
                "module": "pack",
                "label": f"器械包 {row['器械包编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"{row['包名称']}，器械数量 {as_int(row.get('器械数量'))}",
            })
        for row in store.where("request", 申领科室=name):
            result.append({
                "module": "request",
                "label": f"申领单 {row['申领单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"申领 {row['器械包编号']} 共 {as_int(row.get('申领数量'))} 份",
            })
        return result
