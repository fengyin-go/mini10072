"""灭菌批次领域服务：开始灭菌要看设备校验有效期和温度区间，完成灭菌会自动开出一张待监测记录。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, bump, draft, reject, text_of, today
from app.store import store

TEMPERATURE_RANGE = {
    "高压蒸汽": (121, 135),
    "低温等离子": (45, 55),
    "环氧乙烷": (37, 63),
}


class SterilService(BaseModuleService):
    MODULE = "steril"
    ENTITY = "灭菌批次"
    LIST_FIELDS = ["批次编号", "器械包编号", "灭菌方式", "灭菌温度", "操作人", "备注"]
    DETAIL_FIELDS = ["设备编号", "灭菌日期", "失败原因"]
    REQUIRED_FIELDS = ["批次编号", "器械包编号", "灭菌方式"]
    NUMERIC_FIELDS = ["灭菌温度"]
    STATUS_ORDER = ["待灭菌", "灭菌中", "已灭菌", "已失败"]
    ACTION_RULES = {"开始灭菌": "灭菌中", "完成灭菌": "已灭菌", "判定失败": "已失败"}
    TRANSITIONS = {
        "开始灭菌": ["待灭菌"],
        "完成灭菌": ["灭菌中"],
        "判定失败": ["待灭菌", "灭菌中", "已灭菌"],
    }
    NEGATIVE_ACTIONS = ["判定失败"]
    CLOSED_STATUSES = ["已灭菌", "已失败"]
    LINKS = [
        {"label": "灭菌器械包", "module": "pack", "field": "器械包编号"},
        {"label": "所用设备", "module": "device", "field": "设备编号"},
        {"label": "监测记录", "module": "indicator", "field": "批次编号"},
    ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "批次编号")
        pack_code = text_of(entry, "器械包编号")
        pack = store.find_by("pack", "器械包编号", pack_code)
        if pack is None:
            reject(f"批次 {code} 指向的器械包 {pack_code} 不存在")
        method = text_of(entry, "灭菌方式")
        if method not in TEMPERATURE_RANGE:
            reject(f"批次 {code} 的灭菌方式 {method or '空'} 不在可执行的灭菌方式里")
        if action == "开始灭菌":
            if not pack.get("清洗已完成"):
                reject(f"器械包 {pack_code} 还没有完成清洗，批次 {code} 不能开始灭菌")
            device_code = str(values.get("设备编号") or text_of(entry, "设备编号")).strip()
            device = store.find_by("device", "设备编号", device_code)
            if device is None:
                reject(f"批次 {code} 没有指定可用的灭菌设备")
            if device["status"] != "运行中":
                reject(f"设备 {device_code} 当前是「{device['status']}」，只有运行中才能排入灭菌批次")
            if text_of(device, "校验有效期") < today():
                reject(f"设备 {device_code} 的校验有效期 {device['校验有效期']} 已过，批次 {code} 不能开始灭菌")
            low, high = TEMPERATURE_RANGE[method]
            temperature = as_float(values.get("灭菌温度") or entry.get("灭菌温度"))
            if not low <= temperature <= high:
                reject(f"批次 {code} 的灭菌温度 {temperature} 度不在{method}的 {low} 到 {high} 度之间")
            entry["灭菌温度"] = temperature
            entry["设备编号"] = device_code
            if operator:
                entry["操作人"] = operator
        elif action == "完成灭菌":
            entry["灭菌日期"] = str(values.get("灭菌日期") or today()).strip()
            entry["失败原因"] = ""
            waiting = [row for row in store.where("indicator", 批次编号=code)
                       if row["status"] == "待监测"]
            if not waiting:
                store.append("indicator", draft(
                    "待监测",
                    监测编号=f"IND-{store.next_id('indicator'):04d}",
                    批次编号=code,
                    监测方式="生物监测",
                    监测结果="",
                    监测人="",
                    备注=f"由批次 {code} 完成灭菌生成",
                    复测次数=0,
                ))
        elif action == "判定失败":
            reason = str(values.get("失败原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"批次 {code} 判定失败时必须写明失败原因")
            entry["失败原因"] = reason
            pack["清洗已完成"] = False
            pack["status"] = "待清洗"
            pack["pending"] = True
            bump(pack)

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("设备编号", "")
        entry["灭菌日期"] = ""
        entry["失败原因"] = ""

    def related(self, entry) -> list[dict[str, Any]]:
        code = text_of(entry, "批次编号")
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
        device = store.find_by("device", "设备编号", text_of(entry, "设备编号"))
        if device is not None:
            result.append({
                "module": "device",
                "label": f"灭菌设备 {device['设备编号']}",
                "id": device["id"],
                "status": device["status"],
                "summary": f"{device['设备名称']}，校验有效期 {device['校验有效期']}",
            })
        for row in store.where("indicator", 批次编号=code):
            result.append({
                "module": "indicator",
                "label": f"监测记录 {row['监测编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"{row['监测方式']}，结果 {row['监测结果'] or '未出'}",
            })
        for row in store.where("quality", 批次编号=code):
            result.append({
                "module": "quality",
                "label": f"抽检单 {row['抽检单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"{row['抽检项目']}，结论 {row['抽检结论'] or '未出'}",
            })
        return result
