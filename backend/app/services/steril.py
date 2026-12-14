"""灭菌批次领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SterilService(BaseModuleService):
    MODULE = "steril"
    ENTITY = "灭菌批次"
    OPERATION_TERM = "开始灭菌"
    ACTION_HOLD = None
    LIST_FIELDS = ["批次编号", "器械包编号", "灭菌方式", "灭菌温度", "操作人", "备注"]
    REQUIRED_FIELDS = ["批次编号", "器械包编号", "灭菌方式"]
    STATUS_ORDER = ["待灭菌", "灭菌中", "已灭菌", "已失败"]
    ACTION_RULES = {"开始灭菌": "灭菌中", "完成灭菌": "已灭菌", "判定失败": "已失败"}
    NEGATIVE_ACTIONS = []
