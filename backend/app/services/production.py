"""生产日志领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ProductionService(BaseModuleService):
    MODULE = "production"
    ENTITY = "生产日志"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["矿区编号", "开采矿量", "生产日期", "设备运转", "事故次数", "值班员", "备注"]
    REQUIRED_FIELDS = ["矿区编号", "开采矿量", "生产日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交生产日志": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
