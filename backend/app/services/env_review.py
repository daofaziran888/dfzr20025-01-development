"""环保审查领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EnvReviewService(BaseModuleService):
    MODULE = "env_review"
    ENTITY = "环保审查"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["矿区编号", "审查日期", "影响等级", "审查结论", "整改项", "审查机构", "状态"]
    REQUIRED_FIELDS = ["矿区编号", "审查日期", "影响等级"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交环保审查": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
