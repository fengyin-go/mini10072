"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.pack import PackService
from app.services.dept import DeptService
from app.services.wash import WashService
from app.services.steril import SterilService
from app.services.indicator import IndicatorService
from app.services.issue import IssueService
from app.services.use import UseService
from app.services.recall import RecallService
from app.services.device import DeviceService
from app.services.instrument import InstrumentService
from app.services.repair import RepairService
from app.services.request import RequestService
from app.services.shift import ShiftService
from app.services.quality import QualityService
from app.services.report import ReportService
from app.services.audit import AuditService
from app.services.trace import TraceService
from app.services.expiry import ExpiryService
from app.services.slot import SlotService
from app.services.handover import HandoverService

SERVICES: dict[str, BaseModuleService] = {
    "pack": PackService(),
    "dept": DeptService(),
    "wash": WashService(),
    "steril": SterilService(),
    "indicator": IndicatorService(),
    "issue": IssueService(),
    "use": UseService(),
    "recall": RecallService(),
    "device": DeviceService(),
    "instrument": InstrumentService(),
    "repair": RepairService(),
    "request": RequestService(),
    "shift": ShiftService(),
    "quality": QualityService(),
    "report": ReportService(),
    "audit": AuditService(),
    "trace": TraceService(),
    "expiry": ExpiryService(),
    "slot": SlotService(),
    "handover": HandoverService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
