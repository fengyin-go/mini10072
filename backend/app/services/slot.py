"""存放位置领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SlotService(BaseModuleService):
    MODULE = "slot"
    ENTITY = "存放位"
    OPERATION_TERM = "启用位置"
    ACTION_HOLD = None
    LIST_FIELDS = ["位置编号", "存放区", "层架号", "容量", "责任人", "备注"]
    REQUIRED_FIELDS = ["位置编号", "存放区", "层架号"]
    STATUS_ORDER = ["待启用", "使用中", "已满", "已停用"]
    ACTION_RULES = {"启用位置": "使用中", "标记已满": "已满", "停用位置": "已停用"}
    NEGATIVE_ACTIONS = ["停用位置"]
