"""灭菌设备领域服务：校验有效期过期或正在维护的设备不能排入灭菌批次，停用要看有没有在跑的批次。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, reject, text_of, today
from app.store import store


class DeviceService(BaseModuleService):
    MODULE = "device"
    ENTITY = "灭菌设备"
    LIST_FIELDS = ["设备编号", "设备名称", "设备型号", "校验有效期", "责任人", "备注"]
    DETAIL_FIELDS = ["维护原因"]
    REQUIRED_FIELDS = ["设备编号", "设备名称", "设备型号", "校验有效期"]
    STATUS_ORDER = ["待启用", "运行中", "停机维护", "已停用"]
    ACTION_RULES = {"启用设备": "运行中", "转入维护": "停机维护", "停用设备": "已停用"}
    TRANSITIONS = {
        "启用设备": ["待启用", "已停用", "停机维护"],
        "转入维护": ["运行中"],
        "停用设备": ["运行中", "停机维护"],
    }
    NEGATIVE_ACTIONS = ["停用设备"]
    CLOSED_STATUSES = ["已停用"]
    LINKS = [{"label": "使用该设备的灭菌批次", "module": "steril", "field": "设备编号"}]

    def batches(self, code: str) -> list[dict[str, Any]]:
        return store.where("steril", 设备编号=code)

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "设备编号")
        if action == "启用设备":
            if not text_of(entry, "设备型号"):
                reject(f"设备 {code} 没有填写设备型号，不能启用")
            if text_of(entry, "校验有效期") < today():
                reject(f"设备 {code} 的校验有效期 {text_of(entry, '校验有效期')} 已过，重新校验后才能启用")
            entry["维护原因"] = ""
        elif action == "转入维护":
            running = [row for row in self.batches(code) if row["status"] == "灭菌中"]
            if running:
                reject(f"设备 {code} 还有灭菌中的批次 {running[0]['批次编号']}，不能转入维护")
            reason = str(values.get("维护原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"设备 {code} 转入维护时必须写明维护原因")
            entry["维护原因"] = reason
        elif action == "停用设备":
            open_batches = [row for row in self.batches(code)
                            if row["status"] in ("待灭菌", "灭菌中")]
            if open_batches:
                reject(f"设备 {code} 还有 {len(open_batches)} 个未完成的灭菌批次，不能停用")
            entry["维护原因"] = text_of(entry, "维护原因") or str(values.get("备注") or "").strip()

    def after_create(self, entry, snapshot) -> None:
        entry["维护原因"] = ""

    def related(self, entry) -> list[dict[str, Any]]:
        return [
            {
                "module": "steril",
                "label": f"灭菌批次 {row['批次编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"{row['灭菌方式']}，器械包 {row['器械包编号']}",
            }
            for row in self.batches(text_of(entry, "设备编号"))
        ]
