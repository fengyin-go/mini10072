"""追溯报告领域服务：报告要挂在生效的追溯记录上，审核通过会留下一条待归档的审计记录。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, bump, draft, reject, text_of, today
from app.store import store


class ReportService(BaseModuleService):
    MODULE = "report"
    ENTITY = "报告"
    LIST_FIELDS = ["报告编号", "器械包编号", "报告类型", "编制人", "审核人", "备注"]
    DETAIL_FIELDS = ["退回原因", "追溯编号"]
    REQUIRED_FIELDS = ["报告编号", "器械包编号", "报告类型", "编制人"]
    STATUS_ORDER = ["草稿", "已提交", "已审核", "已退回"]
    ACTION_RULES = {"提交报告": "已提交", "审核通过": "已审核", "退回报告": "已退回"}
    TRANSITIONS = {
        "提交报告": ["草稿", "已退回"],
        "审核通过": ["已提交"],
        "退回报告": ["已提交"],
    }
    NEGATIVE_ACTIONS = ["退回报告"]
    CLOSED_STATUSES = ["已审核"]
    LINKS = [
        {"label": "报告的器械包", "module": "pack", "field": "器械包编号"},
        {"label": "依据的追溯记录", "module": "trace", "field": "器械包编号"},
    ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "报告编号")
        pack_code = text_of(entry, "器械包编号")
        pack = store.find_by("pack", "器械包编号", pack_code)
        if pack is None:
            reject(f"报告 {code} 指向的器械包 {pack_code} 不存在")
        if action == "提交报告":
            trace = store.find_by("trace", "器械包编号", pack_code)
            if trace is None or trace["status"] != "已生成":
                reject(f"器械包 {pack_code} 没有生效的追溯记录，报告 {code} 没有可引用的灭菌过程")
            if not text_of(entry, "编制人"):
                reject(f"报告 {code} 提交时必须留下编制人")
            entry["追溯编号"] = trace["追溯编号"]
            entry["退回原因"] = ""
        elif action == "审核通过":
            reviewer = operator or text_of(entry, "审核人")
            if not reviewer:
                reject(f"报告 {code} 审核通过时必须留下审核人")
            if reviewer == text_of(entry, "编制人"):
                reject(f"报告 {code} 的编制人是 {reviewer}，不能自己审核自己")
            entry["审核人"] = reviewer
            store.append("audit", draft(
                "待归档",
                审计编号=f"AUD-{store.next_id('audit'):04d}",
                操作对象=code,
                操作类型="报告审核通过",
                操作人=reviewer,
                操作时间=today(),
                备注=f"报告 {code} 审核通过，器械包 {pack_code}",
                作废原因="",
            ))
        elif action == "退回报告":
            reason = str(values.get("退回原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"报告 {code} 退回时必须写明退回原因")
            entry["退回原因"] = reason
            entry["审核人"] = operator or text_of(entry, "审核人")

    def after_create(self, entry, snapshot) -> None:
        entry["退回原因"] = ""
        entry["追溯编号"] = ""

    def related(self, entry) -> list[dict[str, Any]]:
        pack_code = text_of(entry, "器械包编号")
        result: list[dict[str, Any]] = []
        pack = store.find_by("pack", "器械包编号", pack_code)
        if pack is not None:
            result.append({
                "module": "pack",
                "label": f"器械包 {pack['器械包编号']}",
                "id": pack["id"],
                "status": pack["status"],
                "summary": f"{pack['包名称']}，所属科室 {pack['所属科室']}",
            })
        trace = store.find_by("trace", "器械包编号", pack_code)
        if trace is not None:
            result.append({
                "module": "trace",
                "label": f"追溯记录 {trace['追溯编号']}",
                "id": trace["id"],
                "status": trace["status"],
                "summary": f"批次 {trace['批次编号']}，扫码次数 {trace.get('扫码次数')}",
            })
        return result
