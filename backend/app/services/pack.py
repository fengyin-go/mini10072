"""器械包领域服务：登记清洗要科室已启用且包里还有在用器械，完成灭菌要批次已经放行，发放要占用存放位置。"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.services.base import (
    BaseModuleService,
    as_int,
    bump,
    draft,
    occupy_slot,
    release_slot,
    reject,
    text_of,
    today,
)
from app.store import store

DEFAULT_WASH_METHOD = "手工清洗"
SHELF_LIFE_DAYS = 30


class PackService(BaseModuleService):
    MODULE = "pack"
    ENTITY = "器械包"
    LIST_FIELDS = ["器械包编号", "包名称", "所属科室", "器械数量", "责任人", "备注"]
    DETAIL_FIELDS = ["清洗已完成", "灭菌批次编号", "存放位置", "发放单号", "召回标记", "回收次数"]
    REQUIRED_FIELDS = ["器械包编号", "包名称", "所属科室"]
    NUMERIC_FIELDS = ["器械数量"]
    STATUS_ORDER = ["待清洗", "清洗中", "已灭菌", "已发放"]
    ACTION_RULES = {"登记清洗": "清洗中", "完成灭菌": "已灭菌", "发放器械包": "已发放"}
    TRANSITIONS = {
        "登记清洗": ["待清洗"],
        "完成灭菌": ["清洗中"],
        "发放器械包": ["已灭菌"],
    }
    NEGATIVE_ACTIONS: list[str] = []
    CLOSED_STATUSES = ["已发放"]
    LINKS = [
        {"label": "清洗记录", "module": "wash", "field": "器械包编号"},
        {"label": "灭菌批次", "module": "steril", "field": "器械包编号"},
        {"label": "发放单", "module": "issue", "field": "器械包编号"},
        {"label": "追溯记录", "module": "trace", "field": "器械包编号"},
    ]

    def department(self, name: str) -> dict[str, Any] | None:
        return store.find_by("dept", "科室名称", name) or store.find_by("dept", "科室编号", name)

    def released_batch(self, code: str) -> dict[str, Any] | None:
        """该器械包最近一个已经完成灭菌的批次。"""
        batches = [row for row in store.where("steril", 器械包编号=code)
                   if row["status"] == "已灭菌"]
        return batches[-1] if batches else None

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "器械包编号")
        if action == "登记清洗":
            if entry.get("召回标记"):
                reject(f"器械包 {code} 处于召回状态，召回单结案前不能登记清洗")
            department = self.department(text_of(entry, "所属科室"))
            if department is None:
                reject(f"器械包 {code} 的所属科室 {text_of(entry, '所属科室')} 不在科室台账里")
            if department["status"] != "已启用":
                reject(f"科室 {department['科室名称']} 当前是「{department['status']}」，只有已启用才能接收器械包")
            if as_int(entry.get("器械数量")) <= 0:
                reject(f"器械包 {code} 的器械数量为 0，不能登记清洗")
            usable = [row for row in store.where("instrument", 所属器械包=code)
                      if row["status"] == "在用"]
            if not usable and store.where("instrument", 所属器械包=code):
                reject(f"器械包 {code} 里的器械已全部待检修或报废，不能登记清洗")
            running = [row for row in store.where("wash", 器械包编号=code)
                       if row["status"] in ("待清洗", "清洗中")]
            if running:
                reject(f"器械包 {code} 已有未结束的清洗记录 {running[0]['清洗编号']}，不要重复登记")
            store.append("wash", draft(
                "待清洗",
                清洗编号=f"WASH-{store.next_id('wash'):04d}",
                器械包编号=code,
                清洗方式=str(values.get("清洗方式") or DEFAULT_WASH_METHOD).strip(),
                清洗时长=0,
                操作人=operator or text_of(entry, "责任人"),
                备注=f"由器械包 {code} 登记清洗生成",
                完成时间="",
            ))
            entry["清洗已完成"] = False
        elif action == "完成灭菌":
            if not entry.get("清洗已完成"):
                reject(f"器械包 {code} 还没有完成清洗，不能标记完成灭菌")
            batch = self.released_batch(code)
            if batch is None:
                reject(f"器械包 {code} 还没有已灭菌的批次，不能标记完成灭菌")
            passed = [row for row in store.where("indicator", 批次编号=batch["批次编号"])
                      if row["status"] == "已监测" and text_of(row, "监测结果") == "合格"]
            if not passed:
                reject(f"批次 {batch['批次编号']} 还没有合格的监测记录，器械包 {code} 不能放行")
            recalling = [row for row in store.where("recall", 批次编号=batch["批次编号"])
                         if row["status"] == "召回中"]
            if recalling:
                reject(f"批次 {batch['批次编号']} 正在召回，器械包 {code} 不能放行")
            entry["灭菌批次编号"] = batch["批次编号"]
            if not store.where("trace", 器械包编号=code):
                store.append("trace", draft(
                    "待生成",
                    追溯编号=f"TRC-{store.next_id('trace'):04d}",
                    器械包编号=code,
                    批次编号=batch["批次编号"],
                    生成时间=text_of(batch, "灭菌日期"),
                    扫码次数=0,
                    备注=f"由器械包 {code} 放行生成",
                    生成次数=0,
                    冻结原因="",
                ))
            if not store.where("expiry", 器械包编号=code):
                try:
                    expires = (date.fromisoformat(text_of(batch, "灭菌日期"))
                               + timedelta(days=SHELF_LIFE_DAYS)).isoformat()
                except ValueError:
                    expires = today()
                store.append("expiry", draft(
                    "待处理",
                    提醒编号=f"EXP-{store.next_id('expiry'):04d}",
                    器械包编号=code,
                    失效日期=expires,
                    提醒状态="待处理",
                    责任人=text_of(entry, "责任人"),
                    备注=f"批次 {batch['批次编号']} 放行后生成",
                    延期日期="",
                    延期原因="",
                    处理方式="",
                ))
        elif action == "发放器械包":
            if entry.get("召回标记"):
                reject(f"器械包 {code} 处于召回状态，不能发放")
            trace = store.find_by("trace", "器械包编号", code)
            if trace is None or trace["status"] != "已生成":
                reject(f"器械包 {code} 还没有生效的追溯记录，不能发放")
            for row in store.where("expiry", 器械包编号=code):
                if row["status"] in ("待处理", "已延期") and text_of(row, "失效日期") < today():
                    reject(f"器械包 {code} 的失效日期 {row['失效日期']} 已经过期，不能发放")
            waiting = [row for row in store.where("issue", 器械包编号=code)
                       if row["status"] == "待发放"]
            if not waiting:
                reject(f"器械包 {code} 还没有待发放的发放单，不能直接出库")
            target = str(values.get("存放位置") or text_of(entry, "存放位置")).strip()
            if not target:
                reject(f"器械包 {code} 出库时必须指定存放位置")
            previous = text_of(entry, "存放位置")
            if previous and previous != target:
                release_slot(previous)
            occupy_slot(target)
            entry["存放位置"] = target
            entry["发放单号"] = waiting[0]["发放单号"]
            waiting[0]["存放位置"] = target
            bump(waiting[0])

    def after_create(self, entry, snapshot) -> None:
        entry["清洗已完成"] = False
        entry["召回标记"] = False
        entry["回收次数"] = as_int(entry.get("回收次数"), 0)

    def related(self, entry) -> list[dict[str, Any]]:
        code = text_of(entry, "器械包编号")
        result: list[dict[str, Any]] = []
        for module, label in (
            ("wash", "清洗记录"), ("steril", "灭菌批次"), ("issue", "发放单"),
            ("trace", "追溯记录"), ("expiry", "效期提醒"), ("use", "使用记录"),
        ):
            for row in store.where(module, 器械包编号=code):
                result.append({
                    "module": module,
                    "label": f"{label} {row.get('清洗编号') or row.get('批次编号') or row.get('发放单号') or row.get('追溯编号') or row.get('提醒编号') or row.get('使用编号') or row['id']}",
                    "id": row["id"],
                    "status": row["status"],
                    "summary": str(row.get("备注") or ""),
                })
        return result
