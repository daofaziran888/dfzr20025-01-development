"""派发日志领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DispatchService(BaseModuleService):
    MODULE = "dispatch"
    ENTITY = "派发记录"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["派发时间", "接收端", "任务类型", "任务编号", "租约到期", "回执状态", "记录员"]
    REQUIRED_FIELDS = ["派发时间", "接收端", "任务类型"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交派发记录": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
