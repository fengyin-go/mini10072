"""灭菌监测领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class IndicatorService(BaseModuleService):
    MODULE = "indicator"
    ENTITY = "监测记录"
    OPERATION_TERM = "登记监测"
    ACTION_HOLD = None
    LIST_FIELDS = ["监测编号", "批次编号", "监测方式", "监测结果", "监测人", "备注"]
    REQUIRED_FIELDS = ["监测编号", "批次编号", "监测方式"]
    STATUS_ORDER = ["待监测", "已监测", "不合格", "已复测"]
    ACTION_RULES = {"登记监测": "已监测", "判定不合格": "不合格", "发起复测": "已复测"}
    NEGATIVE_ACTIONS = []
