"""临床使用领域服务：登记使用要凭已签收的发放单和生效的追溯记录，回收会把器械包退回待清洗。"""
from __future__ import annotations

from typing import Any

from app.services.base import (
    BaseModuleService,
    as_int,
    bump,
    draft,
    release_slot,
    reject,
    text_of,
    today,
)
from app.store import store


class UseService(BaseModuleService):
    MODULE = "use"
    ENTITY = "使用记录"
    LIST_FIELDS = ["使用编号", "器械包编号", "使用科室", "使用时间", "使用人", "备注"]
    DETAIL_FIELDS = ["回收时间", "报损原因"]
    REQUIRED_FIELDS = ["使用编号", "器械包编号", "使用科室"]
    STATUS_ORDER = ["待登记", "已登记", "已回收", "已报损"]
    ACTION_RULES = {"登记使用": "已登记", "登记回收": "已回收", "登记报损": "已报损"}
    TRANSITIONS = {
        "登记使用": ["待登记"],
        "登记回收": ["已登记"],
        "登记报损": ["已登记"],
    }
    NEGATIVE_ACTIONS = ["登记报损"]
    CLOSED_STATUSES = ["已回收", "已报损"]
    LINKS = [
        {"label": "使用的器械包", "module": "pack", "field": "器械包编号"},
        {"label": "对应追溯记录", "module": "trace", "field": "器械包编号"},
    ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "使用编号")
        pack_code = text_of(entry, "器械包编号")
        pack = store.find_by("pack", "器械包编号", pack_code)
        if pack is None:
            reject(f"使用记录 {code} 指向的器械包 {pack_code} 不存在")
        if action == "登记使用":
            department = store.find_by("dept", "科室名称", text_of(entry, "使用科室"))
            if department is None or department["status"] != "已启用":
                reject(f"使用科室 {text_of(entry, '使用科室')} 不在已启用的科室台账里")
            signed = [row for row in store.where("issue", 器械包编号=pack_code)
                      if row["status"] == "已签收"]
            if not signed:
                reject(f"器械包 {pack_code} 还没有签收的发放单，不能登记临床使用")
            trace = store.find_by("trace", "器械包编号", pack_code)
            if trace is None or trace["status"] != "已生成":
                reject(f"器械包 {pack_code} 没有生效的追溯记录，临床使用无法回查灭菌过程")
            if not (operator or text_of(entry, "使用人")):
                reject(f"使用记录 {code} 登记使用时必须留下使用人")
            entry["使用人"] = operator or text_of(entry, "使用人")
            entry["使用时间"] = str(values.get("使用时间") or text_of(entry, "使用时间") or today()).strip()
            trace["扫码次数"] = as_int(trace.get("扫码次数")) + 1
            bump(trace)
        elif action in ("登记回收", "登记报损"):
            if pack["status"] != "已发放":
                reject(f"器械包 {pack_code} 当前是「{pack['status']}」，不在临床使用中")
            if action == "登记报损":
                reason = str(values.get("报损原因") or values.get("备注") or "").strip()
                if not reason:
                    reject(f"使用记录 {code} 登记报损时必须写明报损原因")
                entry["报损原因"] = reason
                store.append("audit", draft(
                    "待归档",
                    审计编号=f"AUD-{store.next_id('audit'):04d}",
                    操作对象=code,
                    操作类型="登记报损",
                    操作人=operator or text_of(entry, "使用人"),
                    操作时间=today(),
                    备注=f"器械包 {pack_code} 报损：{reason}",
                    作废原因="",
                ))
            entry["回收时间"] = str(values.get("回收时间") or today()).strip()
            slot = text_of(pack, "存放位置")
            if slot:
                release_slot(slot)
            pack["存放位置"] = ""
            pack["发放单号"] = ""
            pack["清洗已完成"] = False
            pack["status"] = "待清洗"
            pack["pending"] = True
            pack["abnormal"] = action == "登记报损"
            pack["回收次数"] = as_int(pack.get("回收次数")) + 1
            bump(pack)

    def after_create(self, entry, snapshot) -> None:
        entry["回收时间"] = ""
        entry["报损原因"] = ""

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
                "summary": f"{pack['包名称']}，回收次数 {as_int(pack.get('回收次数'))}",
            })
        trace = store.find_by("trace", "器械包编号", pack_code)
        if trace is not None:
            result.append({
                "module": "trace",
                "label": f"追溯记录 {trace['追溯编号']}",
                "id": trace["id"],
                "status": trace["status"],
                "summary": f"批次 {trace['批次编号']}，扫码次数 {as_int(trace.get('扫码次数'))}",
            })
        for row in store.where("issue", 器械包编号=pack_code):
            result.append({
                "module": "issue",
                "label": f"发放单 {row['发放单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"领用科室 {row['领用科室']}",
            })
        return result
