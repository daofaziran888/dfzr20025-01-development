"""路由规则领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RouteService(BaseModuleService):
    MODULE = "route"
    ENTITY = "路由规则"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["规则名称", "消息类型", "目标端", "优先级", "是否启用", "创建人", "备注"]
    REQUIRED_FIELDS = ["规则名称", "消息类型", "目标端"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交路由规则": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
