"""违规记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ViolationService(BaseModuleService):
    MODULE = "violation"
    ENTITY = "违规记录"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["矿区编号", "违规类型", "发现日期", "处罚决定", "整改要求", "执行状态", "记录员"]
    REQUIRED_FIELDS = ["矿区编号", "违规类型", "发现日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交违规记录": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
