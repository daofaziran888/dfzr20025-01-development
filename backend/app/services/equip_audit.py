"""设备验收领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EquipAuditService(BaseModuleService):
    MODULE = "equip_audit"
    ENTITY = "设备验收"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["矿区编号", "设备名称", "规格型号", "验收日期", "验收结论", "验收人", "备注"]
    REQUIRED_FIELDS = ["矿区编号", "设备名称", "规格型号"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交设备验收": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
