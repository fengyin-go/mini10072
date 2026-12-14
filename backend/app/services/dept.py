"""科室台账领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DeptService(BaseModuleService):
    MODULE = "dept"
    ENTITY = "科室"
    OPERATION_TERM = "启用科室"
    ACTION_HOLD = None
    LIST_FIELDS = ["科室编号", "科室名称", "所在楼层", "负责人", "联系方式", "备注"]
    REQUIRED_FIELDS = ["科室编号", "科室名称", "所在楼层"]
    STATUS_ORDER = ["待启用", "已启用", "已停用"]
    ACTION_RULES = {"启用科室": "已启用", "停用科室": "已停用"}
    NEGATIVE_ACTIONS = ["停用科室"]
