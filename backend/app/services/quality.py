"""质量抽检领域服务：抽检不合格会把批次判失败并开出召回单，复检要回到重新灭菌。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, bump, draft, reject, text_of
from app.store import store


class QualityService(BaseModuleService):
    MODULE = "quality"
    ENTITY = "抽检单"
    LIST_FIELDS = ["抽检单号", "批次编号", "抽检项目", "抽检结论", "抽检人", "备注"]
    DETAIL_FIELDS = ["复检次数"]
    REQUIRED_FIELDS = ["抽检单号", "批次编号", "抽检项目"]
    STATUS_ORDER = ["待抽检", "已抽检", "不合格", "已复检"]
    ACTION_RULES = {"登记抽检": "已抽检", "判定不合格": "不合格", "发起复检": "已复检"}
    TRANSITIONS = {
        "登记抽检": ["待抽检"],
        "判定不合格": ["待抽检", "已抽检"],
        "发起复检": ["不合格"],
    }
    NEGATIVE_ACTIONS = ["判定不合格"]
    CLOSED_STATUSES = ["已抽检", "已复检"]
    LINKS = [
        {"label": "被抽检的批次", "module": "steril", "field": "批次编号"},
        {"label": "同批次监测记录", "module": "indicator", "field": "批次编号"},
    ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "抽检单号")
        batch_code = text_of(entry, "批次编号")
        batch = store.find_by("steril", "批次编号", batch_code)
        if batch is None:
            reject(f"抽检单 {code} 指向的批次 {batch_code} 不存在")
        if action == "登记抽检":
            if batch["status"] != "已灭菌":
                reject(f"批次 {batch_code} 当前是「{batch['status']}」，只有已灭菌才能登记抽检")
            conclusion = str(values.get("抽检结论") or text_of(entry, "抽检结论")).strip()
            if conclusion != "合格":
                reject(f"抽检单 {code} 登记抽检只接受合格结论，不合格请走判定不合格")
            sampler = operator or text_of(entry, "抽检人")
            if not sampler:
                reject(f"抽检单 {code} 登记抽检时必须留下抽检人")
            entry["抽检结论"] = conclusion
            entry["抽检人"] = sampler
        elif action == "判定不合格":
            conclusion = str(values.get("抽检结论") or text_of(entry, "抽检结论")).strip()
            if conclusion != "不合格":
                reject(f"抽检单 {code} 判定不合格时必须把抽检结论写成不合格")
            released = [row for row in store.where("pack", 器械包编号=text_of(batch, "器械包编号"))
                        if row["status"] == "已发放"]
            if released:
                reject(f"批次 {batch_code} 的器械包已经发放到临床，抽检不合格前需要先发起召回")
            entry["抽检结论"] = conclusion
            entry["抽检人"] = operator or text_of(entry, "抽检人")
            batch["status"] = "已失败"
            batch["pending"] = False
            batch["abnormal"] = True
            batch["失败原因"] = f"抽检单 {code} 判定不合格"
            bump(batch)
            if not [row for row in store.where("recall", 批次编号=batch_code)
                    if row["status"] in ("待发起", "召回中")]:
                store.append("recall", draft(
                    "待发起",
                    召回单号=f"RCL-{store.next_id('recall'):04d}",
                    批次编号=batch_code,
                    召回原因=f"抽检单 {code} 判定不合格",
                    召回范围=f"批次 {batch_code} 涉及的全部器械包",
                    发起人=operator or text_of(entry, "抽检人"),
                    备注=f"由抽检单 {code} 自动开出",
                    涉及发放单="",
                    追回数量=0,
                    关闭原因="",
                ))
        elif action == "发起复检":
            if batch["status"] != "已失败":
                reject(f"批次 {batch_code} 当前是「{batch['status']}」，只有已失败才能发起复检")
            entry["复检次数"] = as_int(entry.get("复检次数"), 0) + 1
            store.append("quality", draft(
                "待抽检",
                抽检单号=f"QUA-{store.next_id('quality'):04d}",
                批次编号=batch_code,
                抽检项目=text_of(entry, "抽检项目"),
                抽检结论="",
                抽检人="",
                备注=f"由抽检单 {code} 发起复检生成",
                复检次数=entry["复检次数"],
            ))
            batch["status"] = "待灭菌"
            batch["pending"] = True
            batch["abnormal"] = False
            bump(batch)

    def after_create(self, entry, snapshot) -> None:
        entry["复检次数"] = as_int(entry.get("复检次数"), 0)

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
        for row in store.where("indicator", 批次编号=batch_code):
            result.append({
                "module": "indicator",
                "label": f"监测记录 {row['监测编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"{row['监测方式']}，结果 {row['监测结果'] or '未出'}",
            })
        for row in store.where("recall", 批次编号=batch_code):
            result.append({
                "module": "recall",
                "label": f"召回单 {row['召回单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": row["召回原因"],
            })
        return result
