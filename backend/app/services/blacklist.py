"""黑名单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BlacklistService(BaseModuleService):
    MODULE = "blacklist"
    ENTITY = "黑名单"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["企业名称", "列入原因", "列入日期", "列入人", "解除条件", "解除日期", "状态"]
    REQUIRED_FIELDS = ["企业名称", "列入原因", "列入日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交黑名单": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
