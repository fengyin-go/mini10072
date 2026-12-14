"""存放位置领域服务：容量为 0 的位置不能启用，停用前必须先把放在里面的器械包清空。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, reject, text_of
from app.store import store


class SlotService(BaseModuleService):
    MODULE = "slot"
    ENTITY = "存放位"
    LIST_FIELDS = ["位置编号", "存放区", "层架号", "容量", "责任人", "备注"]
    DETAIL_FIELDS = ["已用数量"]
    REQUIRED_FIELDS = ["位置编号", "存放区", "层架号", "容量"]
    NUMERIC_FIELDS = ["容量"]
    STATUS_ORDER = ["待启用", "使用中", "已满", "已停用"]
    ACTION_RULES = {"启用位置": "使用中", "标记已满": "已满", "停用位置": "已停用"}
    TRANSITIONS = {
        "启用位置": ["待启用", "已停用"],
        "标记已满": ["使用中"],
        "停用位置": ["使用中", "已满"],
    }
    NEGATIVE_ACTIONS = ["停用位置"]
    CLOSED_STATUSES = ["已停用"]
    LINKS = [{"label": "放在该位置的器械包", "module": "pack", "field": "存放位置"}]

    def stored_packs(self, code: str) -> list[dict[str, Any]]:
        return [row for row in store.rows("pack") if text_of(row, "存放位置") == code]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "位置编号")
        capacity = as_int(entry.get("容量"))
        used = as_int(entry.get("已用数量"))
        if action == "启用位置":
            if capacity <= 0:
                reject(f"存放位置 {code} 的容量为 {capacity}，不能启用")
            if used > capacity:
                reject(f"存放位置 {code} 已放 {used} 个器械包，超过容量 {capacity}，请先核对后再启用")
        elif action == "标记已满":
            reason = str(values.get("备注") or values.get("标记原因") or "").strip()
            if not reason:
                reject(f"存放位置 {code} 标记已满时必须写明原因")
            if used < capacity:
                entry["容量"] = used
            entry["备注"] = reason
        elif action == "停用位置":
            stored = self.stored_packs(code)
            if stored:
                codes = "、".join(row["器械包编号"] for row in stored[:3])
                reject(f"存放位置 {code} 还放着 {len(stored)} 个器械包（{codes}），不能停用")
            entry["已用数量"] = 0

    def after_create(self, entry, snapshot) -> None:
        entry["已用数量"] = as_int(entry.get("已用数量"), 0)

    def related(self, entry) -> list[dict[str, Any]]:
        return [
            {
                "module": "pack",
                "label": f"器械包 {row['器械包编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"{row['包名称']}，所属科室 {row['所属科室']}",
            }
            for row in self.stored_packs(text_of(entry, "位置编号"))
        ]
