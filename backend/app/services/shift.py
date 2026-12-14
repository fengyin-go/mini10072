"""班次交接领域服务：交班人与接班人不能是同一个人，确认接班只能由接班人本人完成。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, reject, text_of, today
from app.store import store


class ShiftService(BaseModuleService):
    MODULE = "shift"
    ENTITY = "班次交接单"
    LIST_FIELDS = ["交接单号", "班次名称", "交班人", "接班人", "遗留事项", "备注"]
    DETAIL_FIELDS = ["确认时间"]
    REQUIRED_FIELDS = ["交接单号", "班次名称", "交班人", "接班人"]
    STATUS_ORDER = ["待交接", "已交接", "已确认", "已撤回"]
    ACTION_RULES = {"提交交接": "已交接", "确认接班": "已确认", "撤回交接": "已撤回"}
    TRANSITIONS = {
        "提交交接": ["待交接"],
        "确认接班": ["已交接"],
        "撤回交接": ["待交接", "已交接"],
    }
    NEGATIVE_ACTIONS = ["撤回交接"]
    CLOSED_STATUSES = ["已确认", "已撤回"]
    LINKS = [{"label": "本班遗留的灭菌批次", "module": "steril", "field": "操作人"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "交接单号")
        if action == "提交交接":
            if text_of(entry, "交班人") == text_of(entry, "接班人"):
                reject(f"交接单 {code} 的交班人与接班人不能是同一个人")
            if not text_of(entry, "遗留事项"):
                reject(f"交接单 {code} 提交交接时必须写明遗留事项")
        elif action == "确认接班":
            receiver = text_of(entry, "接班人")
            signer = operator or str(values.get("接班人") or "").strip()
            if not signer:
                reject(f"交接单 {code} 确认接班时必须留下接班人")
            if signer != receiver:
                reject(f"交接单 {code} 的接班人是 {receiver}，{signer} 不能代为确认")
            entry["确认时间"] = str(values.get("确认时间") or today()).strip()
        elif action == "撤回交接":
            if text_of(entry, "确认时间"):
                reject(f"交接单 {code} 已经被接班人确认，不能撤回")
            entry["确认时间"] = ""

    def after_create(self, entry, snapshot) -> None:
        entry["确认时间"] = ""

    def related(self, entry) -> list[dict[str, Any]]:
        owner = text_of(entry, "交班人")
        return [
            {
                "module": "steril",
                "label": f"灭菌批次 {row['批次编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"器械包 {row['器械包编号']}，操作人 {row['操作人']}",
            }
            for row in store.where("steril", 操作人=owner)
            if row["status"] in ("待灭菌", "灭菌中")
        ]
