"""回执确认领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class CallbackService(BaseModuleService):
    MODULE = "callback"
    ENTITY = "回执记录"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["任务编号", "回执端", "回执时间", "回执结果", "详情摘要", "接收时间", "确认状态"]
    REQUIRED_FIELDS = ["任务编号", "回执端", "回执时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交回执记录": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
