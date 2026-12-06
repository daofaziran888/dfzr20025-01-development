"""储量评估领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ReserveService(BaseModuleService):
    MODULE = "reserve"
    ENTITY = "储量评估"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["矿区编号", "矿种", "探明储量", "可采储量", "评估日期", "评估机构", "有效期"]
    REQUIRED_FIELDS = ["矿区编号", "矿种", "探明储量"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已更正", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交储量评估": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
