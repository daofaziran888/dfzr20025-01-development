"""许可证续期领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RenewalService(BaseModuleService):
    MODULE = "renewal"
    ENTITY = "续期申请"
    OPERATION_TERM = "提交确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["矿区编号", "许可证号", "到期日期", "申请日期", "审核状态", "续期年限", "经办人"]
    REQUIRED_FIELDS = ["矿区编号", "许可证号", "到期日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交确认": "待确认", "提交续期申请": "已确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
