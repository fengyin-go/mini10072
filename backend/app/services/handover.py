"""发放交接领域服务：交接单跟着发放单走，接收方本人确认签收后发放单才能登记签收。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, bump, reject, text_of, today
from app.store import store


class HandoverService(BaseModuleService):
    MODULE = "handover"
    ENTITY = "发放交接单"
    LIST_FIELDS = ["交接单号", "发放单号", "交出方", "接收方", "交接时间", "备注"]
    DETAIL_FIELDS = ["签收时间"]
    REQUIRED_FIELDS = ["交接单号", "发放单号", "交出方"]
    STATUS_ORDER = ["待交接", "已交接", "已签收", "已撤回"]
    ACTION_RULES = {"提交交接": "已交接", "确认签收": "已签收", "撤回交接": "已撤回"}
    TRANSITIONS = {
        "提交交接": ["待交接"],
        "确认签收": ["已交接"],
        "撤回交接": ["待交接", "已交接"],
    }
    NEGATIVE_ACTIONS = ["撤回交接"]
    CLOSED_STATUSES = ["已签收", "已撤回"]
    LINKS = [{"label": "对应发放单", "module": "issue", "field": "发放单号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "交接单号")
        issue_code = text_of(entry, "发放单号")
        issue = store.find_by("issue", "发放单号", issue_code)
        if issue is None:
            reject(f"交接单 {code} 指向的发放单 {issue_code} 不存在")
        if action == "提交交接":
            if issue["status"] != "已发放":
                reject(f"发放单 {issue_code} 当前是「{issue['status']}」，只有已发放才能提交交接")
            receiver = str(values.get("接收方") or text_of(entry, "接收方")).strip()
            if not receiver:
                reject(f"交接单 {code} 提交交接时必须写明接收方")
            if receiver == text_of(entry, "交出方"):
                reject(f"交接单 {code} 的接收方不能与交出方是同一个人")
            entry["接收方"] = receiver
            entry["交接时间"] = str(values.get("交接时间") or text_of(entry, "交接时间") or today()).strip()
        elif action == "确认签收":
            receiver = text_of(entry, "接收方")
            signer = operator or str(values.get("签收人") or "").strip()
            if not signer:
                reject(f"交接单 {code} 确认签收时必须留下签收人")
            if signer != receiver:
                reject(f"交接单 {code} 的接收方是 {receiver}，{signer} 不能代签")
            entry["签收时间"] = str(values.get("签收时间") or today()).strip()
            issue["签收人"] = signer
            bump(issue)
        elif action == "撤回交接":
            if issue["status"] == "已签收":
                reject(f"发放单 {issue_code} 已经签收，交接单 {code} 不能撤回")
            entry["签收时间"] = ""

    def after_create(self, entry, snapshot) -> None:
        entry["签收时间"] = ""

    def related(self, entry) -> list[dict[str, Any]]:
        issue = store.find_by("issue", "发放单号", text_of(entry, "发放单号"))
        if issue is None:
            return []
        return [{
            "module": "issue",
            "label": f"发放单 {issue['发放单号']}",
            "id": issue["id"],
            "status": issue["status"],
            "summary": f"领用科室 {issue['领用科室']}，发放数量 {issue.get('发放数量')}",
        }]
