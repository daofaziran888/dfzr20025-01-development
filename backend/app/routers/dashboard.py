"""分析仪表盘API：调度系统综合统计。"""
from __future__ import annotations

from fastapi import APIRouter

from app.store import store

router = APIRouter(prefix="/api", tags=["分析仪表盘"])


@router.get("/dashboard")
def get_dashboard() -> dict:
    """综合统计仪表盘：矿区和审批数据总览。"""
    # 矿区模块统计
    zone_rows = store.rows("zone")
    zones_by_status = {
        "已确认": sum(1 for r in zone_rows if r.get("status") == "已确认"),
        "待确认": sum(1 for r in zone_rows if r.get("status") == "待确认"),
        "草稿": sum(1 for r in zone_rows if r.get("status") == "草稿"),
    }

    # 审批任务统计
    dispatch_rows = store.rows("dispatch")
    dispatch_by_result = {
        "已完成": sum(1 for r in dispatch_rows if r.get("回执状态") == "已完成"),
        "超时未回执": sum(1 for r in dispatch_rows if r.get("回执状态") == "超时未回执"),
        "待接收": sum(1 for r in dispatch_rows if r.get("回执状态") == "待接收"),
    }

    # 违规统计
    violation_rows = store.rows("violation")
    violation_by_type = {}
    for r in violation_rows:
        vtype = r.get("违规类型", "其他")
        violation_by_type[vtype] = violation_by_type.get(vtype, 0) + 1

    # 黑名单统计
    bl_rows = store.rows("blacklist")
    active_blacklist = sum(1 for r in bl_rows
                          if r.get("状态") not in ("已解除", "草稿"))

    # 储量汇总（按矿种）
    reserve_rows = store.rows("reserve")
    reserves_by_mineral = {}
    for r in reserve_rows:
        mineral = r.get("矿种", "未知")
        reserves_by_mineral[mineral] = reserves_by_mineral.get(mineral, 0) + 1

    # 生产日志汇总
    prod_rows = store.rows("production")
    total_production = 0
    for r in prod_rows:
        try:
            val = r.get("开采矿量", "0")
            total_production += int(''.join(c for c in str(val) if c.isdigit()) or '0')
        except (ValueError, TypeError):
            pass

    return {
        "ok": True,
        "zones": {
            "total": len(zone_rows),
            "by_status": zones_by_status,
            "by_mineral": reserves_by_mineral,
        },
        "dispatch": {
            "total": len(dispatch_rows),
            "by_result": dispatch_by_result,
        },
        "violations": {
            "total": len(violation_rows),
            "by_type": violation_by_type,
        },
        "blacklist": {
            "total": len(bl_rows),
            "active": active_blacklist,
        },
        "production": {
            "total_records": len(prod_rows),
            "total_output_tons": total_production,
        },
    }


@router.get("/dashboard/zone/{zone_id}")
def zone_detail_dashboard(zone_id: str) -> dict:
    """单个矿区的综合看板。"""
    detail = {}
    # 矿区基本信息
    zone_rows = store.rows("zone")
    zone = next((r for r in zone_rows if str(r.get("矿区编号")) == zone_id), None)
    if zone is None:
        return {"ok": False, "message": f"矿区 {zone_id} 未找到"}
    detail["zone"] = {k: zone.get(k) for k in zone if k not in ("id", "pending", "abnormal")}

    # 储量信息
    reserve_rows = store.rows("reserve")
    reserve = next((r for r in reserve_rows if str(r.get("矿区编号")) == zone_id), None)
    if reserve:
        detail["reserve"] = {k: reserve.get(k) for k in reserve if k not in ("id", "pending", "abnormal")}

    # 开采方案
    plan_rows = store.rows("plan")
    plans = [r for r in plan_rows if str(r.get("矿区编号")) == zone_id]
    detail["plans"] = [{
        k: r.get(k) for k in r if k not in ("id", "pending", "abnormal")
    } for r in plans[:3]]

    # 安全审查
    safety_rows = store.rows("safety")
    safety_items = [r for r in safety_rows if str(r.get("矿区编号")) == zone_id]
    detail["safety"] = [{
        k: r.get(k) for k in r if k not in ("id", "pending", "abnormal")
    } for r in safety_items[:3]]

    # 违规记录
    violation_rows = store.rows("violation")
    violations = [r for r in violation_rows if str(r.get("矿区编号")) == zone_id]
    detail["violations"] = [{
        k: r.get(k) for k in r if k not in ("id", "pending", "abnormal")
    } for r in violations]

    # 生产数据
    prod_rows = store.rows("production")
    productions = [r for r in prod_rows if str(r.get("矿区编号")) == zone_id]
    detail["production"] = [{
        k: r.get(k) for k in r if k not in ("id", "pending", "abnormal")
    } for r in productions[:5]]

    # 许可证续期
    renewal_rows = store.rows("renewal")
    renewals = [r for r in renewal_rows if str(r.get("矿区编号")) == zone_id]
    detail["renewals"] = [{
        k: r.get(k) for k in r if k not in ("id", "pending", "abnormal")
    } for r in renewals]

    return {"ok": True, "dashboard": detail}