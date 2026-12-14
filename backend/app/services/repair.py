"""器械检修领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RepairService(BaseModuleService):
    MODULE = "repair"
    ENTITY = "检修单"
    OPERATION_TERM = "开始检修"
    ACTION_HOLD = None
    LIST_FIELDS = ["检修单号", "器械编号", "检修原因", "检修结论", "检修人", "备注"]
    REQUIRED_FIELDS = ["检修单号", "器械编号", "检修原因"]
    STATUS_ORDER = ["待检修", "检修中", "已修复", "已报废"]
    ACTION_RULES = {"开始检修": "检修中", "完成修复": "已修复", "判定报废": "已报废"}
    NEGATIVE_ACTIONS = []
