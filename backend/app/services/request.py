"""申领单领域服务：审核通过才会生成发放单，同一个器械包同一时间只允许一张在途发放单。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, bump, draft, reject, text_of
from app.store import store


class RequestService(BaseModuleService):
    MODULE = "request"
    ENTITY = "申领单"
    LIST_FIELDS = ["申领单号", "申领科室", "器械包编号", "申领数量", "申领人", "备注"]
    DETAIL_FIELDS = ["审核人", "拒绝原因", "发放单号"]
    REQUIRED_FIELDS = ["申领单号", "申领科室", "器械包编号"]
    NUMERIC_FIELDS = ["申领数量"]
    STATUS_ORDER = ["待审核", "已审核", "已拒绝", "已撤销"]
    ACTION_RULES = {"审核通过": "已审核", "拒绝申领": "已拒绝", "撤销申领": "已撤销"}
    TRANSITIONS = {
        "审核通过": ["待审核"],
        "拒绝申领": ["待审核"],
        "撤销申领": ["待审核"],
    }
    NEGATIVE_ACTIONS = ["拒绝申领", "撤销申领"]
    CLOSED_STATUSES = ["已拒绝", "已撤销"]
    LINKS = [
        {"label": "申领的器械包", "module": "pack", "field": "器械包编号"},
        {"label": "生成的发放单", "module": "issue", "field": "发放单号"},
    ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "申领单号")
        pack_code = text_of(entry, "器械包编号")
        if action == "审核通过":
            department = store.find_by("dept", "科室名称", text_of(entry, "申领科室"))
            if department is None or department["status"] != "已启用":
                reject(f"申领科室 {text_of(entry, '申领科室')} 不在已启用的科室台账里")
            pack = store.find_by("pack", "器械包编号", pack_code)
            if pack is None:
                reject(f"申领单 {code} 指向的器械包 {pack_code} 不存在")
            if pack["status"] != "已灭菌":
                reject(f"器械包 {pack_code} 当前是「{pack['status']}」，只有已灭菌才能审核通过")
            if pack.get("召回标记"):
                reject(f"器械包 {pack_code} 处于召回状态，不能审核通过")
            quantity = as_int(entry.get("申领数量"))
            if quantity <= 0:
                reject(f"申领单 {code} 的申领数量必须大于 0")
            open_issues = [row for row in store.where("issue", 器械包编号=pack_code)
                           if row["status"] in ("待发放", "已发放")]
            if open_issues:
                reject(f"器械包 {pack_code} 已经有在途发放单 {open_issues[0]['发放单号']}，不能重复审核通过")
            entry["审核人"] = operator or text_of(entry, "审核人")
            issue = store.append("issue", draft(
                "待发放",
                发放单号=f"ISS-{store.next_id('issue'):04d}",
                器械包编号=pack_code,
                领用科室=text_of(entry, "申领科室"),
                发放数量=quantity,
                发放人="",
                备注=f"由申领单 {code} 审核通过生成",
                存放位置="",
                签收人="",
                退回原因="",
                交接单号="",
            ))
            entry["发放单号"] = issue["发放单号"]
        elif action == "拒绝申领":
            reason = str(values.get("拒绝原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"申领单 {code} 拒绝时必须写明拒绝原因")
            entry["拒绝原因"] = reason
            entry["审核人"] = operator or text_of(entry, "审核人")
        elif action == "撤销申领":
            entry["审核人"] = ""

    def after_create(self, entry, snapshot) -> None:
        for field in ("审核人", "拒绝原因", "发放单号"):
            entry.setdefault(field, "")

    def related(self, entry) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        pack = store.find_by("pack", "器械包编号", text_of(entry, "器械包编号"))
        if pack is not None:
            result.append({
                "module": "pack",
                "label": f"器械包 {pack['器械包编号']}",
                "id": pack["id"],
                "status": pack["status"],
                "summary": f"{pack['包名称']}，所属科室 {pack['所属科室']}",
            })
        issue = store.find_by("issue", "发放单号", text_of(entry, "发放单号"))
        if issue is not None:
            result.append({
                "module": "issue",
                "label": f"发放单 {issue['发放单号']}",
                "id": issue["id"],
                "status": issue["status"],
                "summary": f"发放数量 {issue.get('发放数量')}",
            })
        return result
