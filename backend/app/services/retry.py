"""重试策略领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RetryService(BaseModuleService):
    MODULE = "retry"
    ENTITY = "重试策略"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["策略名称", "最大重试", "退避间隔", "超时秒数", "适用场景", "创建人", "状态"]
    REQUIRED_FIELDS = ["策略名称", "最大重试", "退避间隔"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交重试策略": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
