"""配额管理领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class QuotaService(BaseModuleService):
    MODULE = "quota"
    ENTITY = "配额配置"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["端名称", "每日限额", "并发上限", "已用量", "重置周期", "创建人", "备注"]
    REQUIRED_FIELDS = ["端名称", "每日限额", "并发上限"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交配额配置": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
