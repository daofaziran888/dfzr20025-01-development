"""统计面板领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class StatsService(BaseModuleService):
    MODULE = "stats"
    ENTITY = "统计指标"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["统计日期", "指标名称", "指标值", "环比变化", "统计口径", "数据来源", "备注"]
    REQUIRED_FIELDS = ["统计日期", "指标名称", "指标值"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交统计指标": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
