"""指标记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class IndicatorService(BaseModuleService):
    MODULE = "indicator"
    ENTITY = "指标记录"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["统计日期", "矿区编号", "生产指标", "安全指标", "环保指标", "达标情况", "备注"]
    REQUIRED_FIELDS = ["统计日期", "矿区编号", "生产指标"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交指标记录": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
