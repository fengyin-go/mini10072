"""申领单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RequestService(BaseModuleService):
    MODULE = "request"
    ENTITY = "申领单"
    OPERATION_TERM = "审核通过"
    ACTION_HOLD = None
    LIST_FIELDS = ["申领单号", "申领科室", "器械包编号", "申领数量", "申领人", "备注"]
    REQUIRED_FIELDS = ["申领单号", "申领科室", "器械包编号"]
    STATUS_ORDER = ["待审核", "已审核", "已拒绝", "已撤销"]
    ACTION_RULES = {"审核通过": "已审核", "拒绝申领": "已拒绝", "撤销申领": "已撤销"}
    NEGATIVE_ACTIONS = ["拒绝申领", "撤销申领"]
