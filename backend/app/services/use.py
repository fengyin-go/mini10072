"""临床使用领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class UseService(BaseModuleService):
    MODULE = "use"
    ENTITY = "使用记录"
    OPERATION_TERM = "登记使用"
    ACTION_HOLD = None
    LIST_FIELDS = ["使用编号", "器械包编号", "使用科室", "使用时间", "使用人", "备注"]
    REQUIRED_FIELDS = ["使用编号", "器械包编号", "使用科室"]
    STATUS_ORDER = ["待登记", "已登记", "已回收", "已报损"]
    ACTION_RULES = {"登记使用": "已登记", "登记回收": "已回收", "登记报损": "已报损"}
    NEGATIVE_ACTIONS = []
