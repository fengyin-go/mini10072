"""召回单领域服务：发起召回会冻结该批次的追溯记录并给器械包打上召回标记，结案前不能重新发放。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, bump, reject, text_of
from app.store import store


class RecallService(BaseModuleService):
    MODULE = "recall"
    ENTITY = "召回单"
    LIST_FIELDS = ["召回单号", "批次编号", "召回原因", "召回范围", "发起人", "备注"]
    DETAIL_FIELDS = ["涉及发放单", "追回数量", "关闭原因"]
    REQUIRED_FIELDS = ["召回单号", "批次编号", "召回原因"]
    STATUS_ORDER = ["待发起", "召回中", "已完成", "已关闭"]
    ACTION_RULES = {"发起召回": "召回中", "完成召回": "已完成", "关闭召回": "已关闭"}
    TRANSITIONS = {
        "发起召回": ["待发起"],
        "完成召回": ["召回中"],
        "关闭召回": ["召回中"],
    }
    NEGATIVE_ACTIONS: list[str] = []
    CLOSED_STATUSES = ["已完成", "已关闭"]
    LINKS = [
        {"label": "召回批次", "module": "steril", "field": "批次编号"},
        {"label": "批次追溯记录", "module": "trace", "field": "批次编号"},
    ]

    def packs_of_batch(self, batch_code: str) -> list[dict[str, Any]]:
        codes = {text_of(row, "器械包编号") for row in store.where("steril", 批次编号=batch_code)}
        return [row for row in store.rows("pack") if text_of(row, "器械包编号") in codes]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "召回单号")
        batch_code = text_of(entry, "批次编号")
        batch = store.find_by("steril", "批次编号", batch_code)
        if batch is None:
            reject(f"召回单 {code} 指向的批次 {batch_code} 不存在")
        packs = self.packs_of_batch(batch_code)
        if action == "发起召回":
            if not text_of(entry, "召回原因"):
                reject(f"召回单 {code} 发起召回时必须写明召回原因")
            if not text_of(entry, "召回范围"):
                reject(f"召回单 {code} 发起召回时必须写明召回范围")
            issues: list[str] = []
            for pack in packs:
                pack["召回标记"] = True
                pack["abnormal"] = True
                bump(pack)
                issues.extend(row["发放单号"] for row in store.where("issue", 器械包编号=pack["器械包编号"]))
            for row in store.where("trace", 批次编号=batch_code):
                if row["status"] == "已生成":
                    row["status"] = "已冻结"
                    row["pending"] = True
                    row["冻结原因"] = f"召回单 {code} 发起召回"
                    bump(row)
            entry["涉及发放单"] = "、".join(issues)
            entry["追回数量"] = 0
        elif action == "完成召回":
            outstanding = [row for row in store.rows("issue")
                           if text_of(row, "器械包编号") in {text_of(p, "器械包编号") for p in packs}
                           and row["status"] in ("待发放", "已发放")]
            if outstanding:
                reject(f"召回单 {code} 还有 {len(outstanding)} 张未退回的发放单，不能完成召回")
            for pack in packs:
                pack["status"] = "待清洗"
                pack["pending"] = True
                pack["清洗已完成"] = False
                pack["召回标记"] = False
                pack["abnormal"] = False
                bump(pack)
            for row in store.where("trace", 批次编号=batch_code):
                if row["status"] in ("已生成", "已冻结"):
                    row["status"] = "已作废"
                    row["pending"] = False
                    row["abnormal"] = True
                    bump(row)
            entry["追回数量"] = len(packs)
        elif action == "关闭召回":
            reason = str(values.get("关闭原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"召回单 {code} 关闭召回时必须写明关闭原因")
            for row in store.where("trace", 批次编号=batch_code):
                if row["status"] == "已冻结":
                    row["status"] = "已生成"
                    row["pending"] = False
                    row["冻结原因"] = ""
                    bump(row)
            for pack in packs:
                pack["召回标记"] = False
                pack["abnormal"] = False
                bump(pack)
            entry["关闭原因"] = reason

    def after_create(self, entry, snapshot) -> None:
        for field in ("涉及发放单", "关闭原因"):
            entry.setdefault(field, "")
        entry["追回数量"] = as_int(entry.get("追回数量"), 0)

    def related(self, entry) -> list[dict[str, Any]]:
        batch_code = text_of(entry, "批次编号")
        result: list[dict[str, Any]] = []
        batch = store.find_by("steril", "批次编号", batch_code)
        if batch is not None:
            result.append({
                "module": "steril",
                "label": f"灭菌批次 {batch['批次编号']}",
                "id": batch["id"],
                "status": batch["status"],
                "summary": f"{batch['灭菌方式']}，器械包 {batch['器械包编号']}",
            })
        for row in store.where("trace", 批次编号=batch_code):
            result.append({
                "module": "trace",
                "label": f"追溯记录 {row['追溯编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"器械包 {row['器械包编号']}，扫码次数 {as_int(row.get('扫码次数'))}",
            })
        return result
