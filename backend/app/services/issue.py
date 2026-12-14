"""发放单领域服务：确认发放要器械包已经出库并生成发放交接单，签收要看交接单是否已经签收。"""
from __future__ import annotations

from typing import Any

from app.services.base import (
    BaseModuleService,
    as_int,
    bump,
    draft,
    reject,
    text_of,
    today,
)
from app.store import store


class IssueService(BaseModuleService):
    MODULE = "issue"
    ENTITY = "发放单"
    LIST_FIELDS = ["发放单号", "器械包编号", "领用科室", "发放数量", "发放人", "备注"]
    DETAIL_FIELDS = ["存放位置", "签收人", "退回原因", "交接单号"]
    REQUIRED_FIELDS = ["发放单号", "器械包编号", "领用科室"]
    NUMERIC_FIELDS = ["发放数量"]
    STATUS_ORDER = ["待发放", "已发放", "已签收", "已退回"]
    ACTION_RULES = {"确认发放": "已发放", "登记签收": "已签收", "退回发放": "已退回"}
    TRANSITIONS = {
        "确认发放": ["待发放"],
        "登记签收": ["已发放"],
        "退回发放": ["待发放", "已发放"],
    }
    NEGATIVE_ACTIONS = ["退回发放"]
    CLOSED_STATUSES = ["已签收", "已退回"]
    LINKS = [
        {"label": "发放的器械包", "module": "pack", "field": "器械包编号"},
        {"label": "发放交接单", "module": "handover", "field": "发放单号"},
        {"label": "来源申领单", "module": "request", "field": "发放单号"},
    ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "发放单号")
        pack_code = text_of(entry, "器械包编号")
        pack = store.find_by("pack", "器械包编号", pack_code)
        if pack is None:
            reject(f"发放单 {code} 指向的器械包 {pack_code} 不存在")
        if action == "确认发放":
            if pack["status"] != "已发放":
                reject(f"器械包 {pack_code} 当前是「{pack['status']}」，只有已经出库才能确认发放")
            if as_int(entry.get("发放数量")) <= 0:
                reject(f"发放单 {code} 的发放数量必须大于 0")
            if not (operator or text_of(entry, "发放人")):
                reject(f"发放单 {code} 确认发放时必须留下发放人")
            if operator:
                entry["发放人"] = operator
            entry["存放位置"] = text_of(entry, "存放位置") or text_of(pack, "存放位置")
            handover = store.find_by("handover", "发放单号", code)
            if handover is None:
                handover = store.append("handover", draft(
                    "待交接",
                    交接单号=f"HND-{store.next_id('handover'):04d}",
                    发放单号=code,
                    交出方=operator or text_of(entry, "发放人"),
                    接收方="",
                    交接时间=today(),
                    备注=f"由发放单 {code} 确认发放生成",
                    签收时间="",
                ))
            entry["交接单号"] = handover["交接单号"]
            pack["发放单号"] = code
            bump(pack)
        elif action == "登记签收":
            handover = store.find_by("handover", "发放单号", code)
            if handover is None or handover["status"] != "已签收":
                reject(f"发放单 {code} 的发放交接单还没有签收，不能直接登记签收")
            signer = operator or str(values.get("签收人") or "").strip()
            if not signer:
                reject(f"发放单 {code} 登记签收时必须留下签收人")
            entry["签收人"] = signer
        elif action == "退回发放":
            reason = str(values.get("退回原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"发放单 {code} 退回时必须写明退回原因")
            entry["退回原因"] = reason
            handover = store.find_by("handover", "发放单号", code)
            if handover is not None and handover["status"] in ("待交接", "已交接"):
                handover["status"] = "已撤回"
                handover["pending"] = False
                handover["abnormal"] = True
                bump(handover)
            pack["status"] = "已灭菌"
            pack["pending"] = True
            pack["发放单号"] = ""
            bump(pack)

    def after_create(self, entry, snapshot) -> None:
        for field in ("存放位置", "签收人", "退回原因", "交接单号"):
            entry.setdefault(field, "")

    def related(self, entry) -> list[dict[str, Any]]:
        code = text_of(entry, "发放单号")
        result: list[dict[str, Any]] = []
        pack = store.find_by("pack", "器械包编号", text_of(entry, "器械包编号"))
        if pack is not None:
            result.append({
                "module": "pack",
                "label": f"器械包 {pack['器械包编号']}",
                "id": pack["id"],
                "status": pack["status"],
                "summary": f"{pack['包名称']}，存放位置 {pack.get('存放位置') or '未指定'}",
            })
        for row in store.where("handover", 发放单号=code):
            result.append({
                "module": "handover",
                "label": f"发放交接单 {row['交接单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"交出方 {row['交出方']}，接收方 {row['接收方'] or '未填'}",
            })
        for row in store.where("request", 发放单号=code):
            result.append({
                "module": "request",
                "label": f"申领单 {row['申领单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"申领科室 {row['申领科室']}",
            })
        return result
