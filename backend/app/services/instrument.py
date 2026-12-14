"""器械档案领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class InstrumentService(BaseModuleService):
    MODULE = "instrument"
    ENTITY = "器械"
    OPERATION_TERM = "标记待检修"
    ACTION_HOLD = None
    LIST_FIELDS = ["器械编号", "器械名称", "器械类别", "所属器械包", "购入日期", "备注"]
    REQUIRED_FIELDS = ["器械编号", "器械名称", "器械类别"]
    STATUS_ORDER = ["在用", "待检修", "已报废"]
    ACTION_RULES = {"标记待检修": "待检修", "报废器械": "已报废"}
    NEGATIVE_ACTIONS = []
