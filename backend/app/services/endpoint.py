"""接收端注册领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EndpointService(BaseModuleService):
    MODULE = "endpoint"
    ENTITY = "接收端"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["端名称", "端类型", "回调地址", "协议版本", "负责人", "注册日期", "在线状态"]
    REQUIRED_FIELDS = ["端名称", "端类型", "回调地址"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交接收端": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
