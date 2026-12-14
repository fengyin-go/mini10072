"""器械包领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PackService(BaseModuleService):
    MODULE = "pack"
    ENTITY = "器械包"
    OPERATION_TERM = "登记清洗"
    ACTION_HOLD = None
    LIST_FIELDS = ["器械包编号", "包名称", "所属科室", "器械数量", "责任人", "备注"]
    REQUIRED_FIELDS = ["器械包编号", "包名称", "所属科室"]
    STATUS_ORDER = ["待清洗", "清洗中", "已灭菌", "已发放"]
    ACTION_RULES = {"登记清洗": "清洗中", "完成灭菌": "已灭菌", "发放器械包": "已发放"}
    NEGATIVE_ACTIONS = []
