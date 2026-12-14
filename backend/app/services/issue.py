"""发放单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class IssueService(BaseModuleService):
    MODULE = "issue"
    ENTITY = "发放单"
    OPERATION_TERM = "确认发放"
    ACTION_HOLD = None
    LIST_FIELDS = ["发放单号", "器械包编号", "领用科室", "发放数量", "发放人", "备注"]
    REQUIRED_FIELDS = ["发放单号", "器械包编号", "领用科室"]
    STATUS_ORDER = ["待发放", "已发放", "已签收", "已退回"]
    ACTION_RULES = {"确认发放": "已发放", "登记签收": "已签收", "退回发放": "已退回"}
    NEGATIVE_ACTIONS = []
