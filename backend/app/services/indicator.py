"""灭菌监测领域服务：合格结果才允许放行器械包，不合格会把批次判失败并要求重新灭菌。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, bump, draft, reject, text_of
from app.store import store

MONITOR_METHODS = ("生物监测", "化学监测", "物理监测")


class IndicatorService(BaseModuleService):
    MODULE = "indicator"
    ENTITY = "监测记录"
    LIST_FIELDS = ["监测编号", "批次编号", "监测方式", "监测结果", "监测人", "备注"]
    DETAIL_FIELDS = ["复测次数"]
    REQUIRED_FIELDS = ["监测编号", "批次编号", "监测方式"]
    STATUS_ORDER = ["待监测", "已监测", "不合格", "已复测"]
    ACTION_RULES = {"登记监测": "已监测", "判定不合格": "不合格", "发起复测": "已复测"}
    TRANSITIONS = {
        "登记监测": ["待监测"],
        "判定不合格": ["待监测", "已监测"],
        "发起复测": ["不合格"],
    }
    NEGATIVE_ACTIONS = ["判定不合格"]
    CLOSED_STATUSES = ["已监测", "已复测"]
    LINKS = [
        {"label": "被监测的批次", "module": "steril", "field": "批次编号"},
        {"label": "同批次抽检单", "module": "quality", "field": "批次编号"},
    ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "监测编号")
        batch_code = text_of(entry, "批次编号")
        batch = store.find_by("steril", "批次编号", batch_code)
        if batch is None:
            reject(f"监测记录 {code} 指向的批次 {batch_code} 不存在")
        method = text_of(entry, "监测方式")
        if method not in MONITOR_METHODS:
            reject(f"监测记录 {code} 的监测方式 {method or '空'} 不在可执行的监测方式里")
        if action == "登记监测":
            if batch["status"] != "已灭菌":
                reject(f"批次 {batch_code} 当前是「{batch['status']}」，只有已灭菌才能登记监测结果")
            result = str(values.get("监测结果") or text_of(entry, "监测结果")).strip()
            if result != "合格":
                reject(f"监测记录 {code} 登记监测只接受合格结果，不合格请走判定不合格")
            watcher = operator or text_of(entry, "监测人")
            if not watcher:
                reject(f"监测记录 {code} 登记监测时必须留下监测人")
            entry["监测结果"] = result
            entry["监测人"] = watcher
        elif action == "判定不合格":
            result = str(values.get("监测结果") or text_of(entry, "监测结果")).strip()
            if result != "不合格":
                reject(f"监测记录 {code} 判定不合格时必须把监测结果写成不合格")
            if batch["status"] == "已失败":
                reject(f"批次 {batch_code} 已经判定失败，监测记录 {code} 不需要重复判定")
            released = [row for row in store.where("pack", 器械包编号=text_of(batch, "器械包编号"))
                        if row["status"] == "已发放"]
            if released:
                reject(f"批次 {batch_code} 的器械包已经发放到临床，判定不合格前需要先发起召回")
            entry["监测结果"] = result
            entry["监测人"] = operator or text_of(entry, "监测人")
            batch["status"] = "已失败"
            batch["pending"] = False
            batch["abnormal"] = True
            batch["失败原因"] = f"监测记录 {code} 判定不合格"
            bump(batch)
        elif action == "发起复测":
            if batch["status"] != "已失败":
                reject(f"批次 {batch_code} 当前是「{batch['status']}」，只有已失败才能发起复测")
            entry["复测次数"] = as_int(entry.get("复测次数"), 0) + 1
            store.append("indicator", draft(
                "待监测",
                监测编号=f"IND-{store.next_id('indicator'):04d}",
                批次编号=batch_code,
                监测方式=method,
                监测结果="",
                监测人="",
                备注=f"由监测记录 {code} 发起复测生成",
                复测次数=entry["复测次数"],
            ))
            batch["status"] = "待灭菌"
            batch["pending"] = True
            batch["abnormal"] = False
            bump(batch)

    def after_create(self, entry, snapshot) -> None:
        entry["复测次数"] = as_int(entry.get("复测次数"), 0)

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
        for row in store.where("quality", 批次编号=batch_code):
            result.append({
                "module": "quality",
                "label": f"抽检单 {row['抽检单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"{row['抽检项目']}，结论 {row['抽检结论'] or '未出'}",
            })
        return result
