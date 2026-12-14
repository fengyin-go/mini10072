"""审计记录领域服务：归档前要核对操作对象与操作人，作废必须留下原因。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, reject, text_of
from app.store import store


class AuditService(BaseModuleService):
    MODULE = "audit"
    ENTITY = "审计记录"
    LIST_FIELDS = ["审计编号", "操作对象", "操作类型", "操作人", "操作时间", "备注"]
    DETAIL_FIELDS = ["作废原因"]
    REQUIRED_FIELDS = ["审计编号", "操作对象", "操作类型", "操作人"]
    STATUS_ORDER = ["待归档", "已归档", "已作废"]
    ACTION_RULES = {"归档记录": "已归档", "作废记录": "已作废"}
    TRANSITIONS = {
        "归档记录": ["待归档"],
        "作废记录": ["待归档"],
    }
    NEGATIVE_ACTIONS = ["作废记录"]
    CLOSED_STATUSES = ["已归档", "已作废"]
    LINKS = [{"label": "同对象的其它审计记录", "module": "audit", "field": "操作对象"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "审计编号")
        if action == "归档记录":
            if not text_of(entry, "操作对象") or not text_of(entry, "操作类型"):
                reject(f"审计记录 {code} 归档前必须写清操作对象与操作类型")
            if not text_of(entry, "操作人"):
                reject(f"审计记录 {code} 归档前必须写清操作人")
            entry["作废原因"] = ""
        elif action == "作废记录":
            reason = str(values.get("作废原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"审计记录 {code} 作废时必须写明作废原因")
            entry["作废原因"] = reason

    def after_create(self, entry, snapshot) -> None:
        entry["作废原因"] = ""

    def related(self, entry) -> list[dict[str, Any]]:
        target = text_of(entry, "操作对象")
        return [
            {
                "module": "audit",
                "label": f"审计记录 {row['审计编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"{row['操作类型']}，操作人 {row['操作人']}",
            }
            for row in store.where("audit", 操作对象=target)
            if row["id"] != entry["id"]
        ]
