"""灭菌追溯领域服务：一个器械包同时只能有一条生效追溯，作废与冻结都要看发放和召回的进度。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, bump, reject, text_of, today
from app.store import store


class TraceService(BaseModuleService):
    MODULE = "trace"
    ENTITY = "追溯记录"
    LIST_FIELDS = ["追溯编号", "器械包编号", "批次编号", "生成时间", "扫码次数", "备注"]
    DETAIL_FIELDS = ["生成次数", "冻结原因"]
    REQUIRED_FIELDS = ["追溯编号", "器械包编号", "批次编号"]
    NUMERIC_FIELDS = ["扫码次数"]
    STATUS_ORDER = ["待生成", "已生成", "已作废", "已冻结"]
    ACTION_RULES = {"生成追溯": "已生成", "作废追溯": "已作废", "冻结追溯": "已冻结"}
    TRANSITIONS = {
        "生成追溯": ["待生成", "已作废"],
        "作废追溯": ["已生成"],
        "冻结追溯": ["已生成"],
    }
    NEGATIVE_ACTIONS = ["作废追溯"]
    CLOSED_STATUSES = ["已作废"]
    LINKS = [
        {"label": "对应器械包", "module": "pack", "field": "器械包编号"},
        {"label": "对应灭菌批次", "module": "steril", "field": "批次编号"},
    ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "追溯编号")
        pack_code = text_of(entry, "器械包编号")
        batch_code = text_of(entry, "批次编号")
        pack = store.find_by("pack", "器械包编号", pack_code)
        batch = store.find_by("steril", "批次编号", batch_code)
        if pack is None or batch is None:
            reject(f"追溯记录 {code} 指向的器械包或批次不存在")
        if action == "生成追溯":
            if pack["status"] not in ("已灭菌", "已发放"):
                reject(f"器械包 {pack_code} 当前是「{pack['status']}」，只有已灭菌或已发放才能生成追溯")
            if batch["status"] != "已灭菌":
                reject(f"批次 {batch_code} 当前是「{batch['status']}」，只有已灭菌才能生成追溯")
            passed = [row for row in store.where("indicator", 批次编号=batch_code)
                      if row["status"] == "已监测" and text_of(row, "监测结果") == "合格"]
            if not passed:
                reject(f"批次 {batch_code} 没有合格的监测记录，追溯记录 {code} 不能生成")
            live = [row for row in store.where("trace", 器械包编号=pack_code)
                    if row["status"] in ("已生成", "已冻结") and row["id"] != entry["id"]]
            if live:
                reject(f"器械包 {pack_code} 已经有生效追溯 {live[0]['追溯编号']}，不能重复生成")
            count = as_int(entry.get("生成次数"), 0) + 1
            entry["生成次数"] = count
            entry["生成时间"] = str(values.get("生成时间") or text_of(batch, "灭菌日期") or today()).strip()
            entry["扫码次数"] = 0
            entry["冻结原因"] = ""
        elif action == "作废追溯":
            signed = [row for row in store.where("issue", 器械包编号=pack_code)
                      if row["status"] == "已签收"]
            if signed:
                reject(f"器械包 {pack_code} 的发放单 {signed[0]['发放单号']} 已经签收，追溯记录 {code} 不能作废")
            used = [row for row in store.where("use", 器械包编号=pack_code)
                    if row["status"] == "已登记"]
            if used:
                reject(f"器械包 {pack_code} 已有临床使用记录 {used[0]['使用编号']}，追溯记录 {code} 不能作废")
            entry["扫码次数"] = 0
        elif action == "冻结追溯":
            recalling = [row for row in store.where("recall", 批次编号=batch_code)
                         if row["status"] == "召回中"]
            if not recalling:
                reject(f"批次 {batch_code} 没有召回中的召回单，追溯记录 {code} 不能冻结")
            reason = str(values.get("冻结原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"追溯记录 {code} 冻结时必须写明冻结原因")
            entry["冻结原因"] = reason

    def after_create(self, entry, snapshot) -> None:
        entry["生成次数"] = as_int(entry.get("生成次数"), 0)
        entry["冻结原因"] = ""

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
        batch = store.find_by("steril", "批次编号", text_of(entry, "批次编号"))
        if batch is not None:
            result.append({
                "module": "steril",
                "label": f"灭菌批次 {batch['批次编号']}",
                "id": batch["id"],
                "status": batch["status"],
                "summary": f"{batch['灭菌方式']}，灭菌日期 {batch.get('灭菌日期') or '未填'}",
            })
        for row in store.where("use", 器械包编号=text_of(entry, "器械包编号")):
            result.append({
                "module": "use",
                "label": f"使用记录 {row['使用编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"使用科室 {row['使用科室']}",
            })
        return result
