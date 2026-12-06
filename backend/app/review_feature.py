"""方案审核依据管理：评估凭据视图、受理、更正、复核与补评。

- 凭据视图按矿区、矿种和方案审核日组织，按评估日排列，列出评估机构、可采量和有效期；
- 受理时从视图选定凭据并把实际使用的材料编号写进回执，重复提交同一笔审核只认第一次选中的凭据；
- 送去核对的材料须在该次受理时有效且已确认；
- 评估机构更正报告时生成新版本，原凭据保留当时的可采储量与评估机构，仍可查询；
- 在审的审核可凭已受理的依据完成资料核对并复核签发，或转为补评后再次送评；
- 补发（更正）的报告需重新确认并重新受理，不能悄悄当成已经核对过的材料；
- 已更正的旧报告不得用于新的受理。
"""
from __future__ import annotations

from datetime import date
import re
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.store import store

router = APIRouter(prefix="/api/review", tags=["方案审核"])

REVIEW_MODULE = "plan_review"
RESERVE_MODULE = "reserve"

# 审核状态：核对中 → 已核对 → 复核通过/复核不通过 → 已签发；未签发的可转 待补评 → 重新受理回到 核对中
REVIEW_OPEN = ("核对中", "已核对", "复核不通过")

_AMOUNT_UNITS = {"亿吨": 100_000_000, "万吨": 10_000, "吨": 1}


def _parse_amount(text: Any) -> float | None:
    """把「50万吨」解析成吨数；无法解析返回 None。"""
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(亿吨|万吨|吨)?\s*", str(text or ""))
    if not match:
        return None
    return float(match.group(1)) * _AMOUNT_UNITS.get(match.group(2) or "吨", 1)


def _parse_day(text: Any) -> date | None:
    match = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", str(text or ""))
    if not match:
        return None
    try:
        return date(*map(int, match.groups()))
    except ValueError:
        return None


def _parse_validity(text: Any) -> tuple[date, date] | None:
    """把「2025-10-15至2028-10-14」解析成起止日期；无法解析返回 None。"""
    found = re.findall(r"(\d{4})-(\d{1,2})-(\d{1,2})", str(text or ""))
    if len(found) < 2:
        return None
    try:
        return date(*map(int, found[0])), date(*map(int, found[1]))
    except ValueError:
        return None


def _report_no(row: dict) -> str:
    return str(row.get("报告编号") or f"RES-{int(row.get('id', 0)):04d}")


def _version(row: dict) -> int:
    try:
        return int(row.get("版本") or 1)
    except (TypeError, ValueError):
        return 1


def _material_no(row: dict) -> str:
    """材料编号：报告编号 + 版本，写进回执。"""
    return f"{_report_no(row)}-v{_version(row)}"


def _credential_usable(row: dict, on: date) -> bool:
    """送去核对的材料须在该次受理时有效且已确认。"""
    if row.get("status") != "已确认":
        return False
    validity = _parse_validity(row.get("有效期"))
    return bool(validity) and validity[0] <= on <= validity[1]


def _credential_item(row: dict, on: date) -> dict[str, Any]:
    return {
        "凭据ID": row.get("id"),
        "材料编号": _material_no(row),
        "矿区编号": row.get("矿区编号"),
        "矿种": row.get("矿种"),
        "评估机构": row.get("评估机构"),
        "可采储量": row.get("可采储量"),
        "评估日期": row.get("评估日期"),
        "有效期": row.get("有效期"),
        "状态": row.get("status"),
        "已更正": row.get("status") == "已更正",
        "可否受理": _credential_usable(row, on),
    }


def _receipt(review: dict) -> dict[str, Any]:
    """受理回执：实际使用的材料编号写在这里。"""
    return {
        "回执编号": f"RCPT-{int(review.get('id', 0)):05d}",
        "方案编号": review.get("方案编号"),
        "矿区编号": review.get("矿区编号"),
        "矿种": review.get("矿种"),
        "申请量": review.get("申请量"),
        "审核日": review.get("审核日"),
        "材料编号": review.get("材料编号"),
        "受理历史": review.get("受理历史", []),
        "状态": review.get("status"),
    }


def _credential_note(review: dict) -> dict[str, Any]:
    """凭据现状：曾引用的报告被更正后，原凭据仍能查出当时的可采储量和评估机构。"""
    note: dict[str, Any] = {"材料编号": review.get("材料编号"), "凭据现状": "未知"}
    row = store.find(RESERVE_MODULE, int(review.get("凭据ID") or 0))
    if row is None:
        return note
    note.update(
        凭据现状=row.get("status"),
        可采储量=row.get("可采储量"),
        评估机构=row.get("评估机构"),
    )
    if row.get("status") == "已更正":
        report = _report_no(row)
        versions = [r for r in store.rows(RESERVE_MODULE) if _report_no(r) == report]
        current = max(versions, key=_version, default=None)
        if current is not None and current.get("id") != row.get("id"):
            note["现行版本"] = {
                "材料编号": _material_no(current),
                "可采储量": current.get("可采储量"),
                "状态": current.get("status"),
            }
    return note


def _find_review(review_id: int) -> dict:
    review = store.find(REVIEW_MODULE, review_id)
    if review is None:
        raise HTTPException(404, f"方案审核 {review_id} 不存在")
    return review


def _ensure_credential(credential: dict, zone: str, mineral: str, on: date) -> None:
    """受理校验：凭据须属于该矿区矿种、已确认、未更正且在有效期内。"""
    if credential.get("矿区编号") != zone or credential.get("矿种") != mineral:
        raise HTTPException(409, "凭据与方案的矿区或矿种不符")
    status = credential.get("status")
    if status == "已更正":
        raise HTTPException(409, "该报告已更正，请使用现行有效版本")
    if status != "已确认":
        raise HTTPException(409, f"凭据状态为「{status}」，受理时须为已确认")
    validity = _parse_validity(credential.get("有效期"))
    if validity is None:
        raise HTTPException(409, "凭据有效期未确定，无法受理")
    if not validity[0] <= on <= validity[1]:
        raise HTTPException(409, "凭据在受理日不在有效期内")


def _snapshot(credential: dict) -> dict[str, Any]:
    return {
        "可采储量": credential.get("可采储量"),
        "评估机构": credential.get("评估机构"),
        "评估日期": credential.get("评估日期"),
        "有效期": credential.get("有效期"),
        "版本": _version(credential),
    }


class AcceptPayload(BaseModel):
    矿区编号: str = Field(min_length=1)
    矿种: str = Field(min_length=1)
    方案编号: str = Field(min_length=1)
    申请量: str = Field(min_length=1)
    审核日: date
    凭据ID: int


class RecheckPayload(BaseModel):
    复核人: str = Field(min_length=1)
    结论: str = Field(pattern="^(可签发|不予签发)$")
    意见: str | None = None


class SupplementPayload(BaseModel):
    待补范围: str | None = None
    原因: str | None = None


class ReacceptPayload(BaseModel):
    凭据ID: int
    审核日: date | None = None


class CorrectionPayload(BaseModel):
    凭据ID: int
    新可采储量: str = Field(min_length=1)
    评估机构: str | None = None
    评估日期: date | None = None
    有效期: str | None = None
    更正说明: str | None = None


@router.get("/credentials")
def credentials(
    矿区编号: str = Query(min_length=1),
    矿种: str = Query(min_length=1),
    审核日: date | None = None,
) -> dict[str, Any]:
    """评估凭据视图：按矿区、矿种和方案审核日组织，按评估日排列。"""
    if isinstance(审核日, str):
        审核日 = _parse_day(审核日)
    on = 审核日 or date.today()
    rows = [
        row for row in store.rows(RESERVE_MODULE)
        if row.get("矿区编号") == 矿区编号 and row.get("矿种") == 矿种
    ]
    rows.sort(key=lambda row: (_parse_day(row.get("评估日期")) or date.max, int(row.get("id", 0))))
    items = [_credential_item(row, on) for row in rows]
    return {
        "矿区编号": 矿区编号,
        "矿种": 矿种,
        "审核日": on.isoformat(),
        "items": items,
        "total": len(items),
    }


@router.post("/accept", status_code=201)
def accept(payload: AcceptPayload) -> dict[str, Any]:
    """受理方案审核：从凭据视图选定依据，材料编号写进回执；重复提交只认第一次。"""
    if _parse_amount(payload.申请量) is None:
        raise HTTPException(409, "申请量需为「数字+单位」格式（如 50万吨）")
    with store.edit(REVIEW_MODULE):
        reviews = store.rows(REVIEW_MODULE)
        existing = next(
            (row for row in reviews
             if row.get("矿区编号") == payload.矿区编号 and row.get("方案编号") == payload.方案编号),
            None,
        )
        if existing is not None:
            return {
                "ok": True,
                "message": "重复提交：同一笔方案审核只认一次选中的凭据",
                "entry": existing,
                "回执": _receipt(existing),
            }
        credential = store.find(RESERVE_MODULE, payload.凭据ID)
        if credential is None:
            raise HTTPException(404, f"评估凭据 {payload.凭据ID} 不存在")
        _ensure_credential(credential, payload.矿区编号, payload.矿种, payload.审核日)
        review = {
            "id": max((int(row.get("id", 0)) for row in reviews), default=0) + 1,
            "矿区编号": payload.矿区编号,
            "矿种": payload.矿种,
            "方案编号": payload.方案编号,
            "申请量": payload.申请量,
            "审核日": payload.审核日.isoformat(),
            "凭据ID": credential["id"],
            "材料编号": _material_no(credential),
            "凭据快照": _snapshot(credential),
            "受理历史": [{
                "受理日": payload.审核日.isoformat(),
                "凭据ID": credential["id"],
                "材料编号": _material_no(credential),
            }],
            "待补范围": None,
            "复核": None,
            "status": "核对中",
            "pending": True,
            "abnormal": False,
        }
        reviews.append(review)
        return {
            "ok": True,
            "message": f"方案审核已受理，材料编号 {review['材料编号']}",
            "entry": review,
            "回执": _receipt(review),
        }


@router.get("/reviews")
def reviews(
    矿区编号: str | None = None,
    方案编号: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    rows = list(store.rows(REVIEW_MODULE))
    if 矿区编号:
        rows = [row for row in rows if row.get("矿区编号") == 矿区编号]
    if 方案编号:
        rows = [row for row in rows if row.get("方案编号") == 方案编号]
    if status:
        rows = [row for row in rows if row.get("status") == status]
    return {"items": rows, "total": len(rows)}


@router.get("/reviews/{review_id}")
def review_detail(review_id: int) -> dict[str, Any]:
    review = _find_review(review_id)
    return {"entry": review, "回执": _receipt(review), "凭据": _credential_note(review)}


@router.get("/reviews/{review_id}/receipt")
def receipt(review_id: int) -> dict[str, Any]:
    return _receipt(_find_review(review_id))


@router.post("/reviews/{review_id}/check")
def check(review_id: int) -> dict[str, Any]:
    """完成资料核对：只依据受理时选定的凭据，更正后的补发报告需重新受理。"""
    with store.edit(REVIEW_MODULE):
        review = _find_review(review_id)
        if review.get("status") != "核对中":
            raise HTTPException(409, f"当前状态为「{review.get('status')}」，不能完成核对")
        review["status"] = "已核对"
        return {
            "ok": True,
            "message": f"资料核对完成，依据受理时的凭据 {review['材料编号']}",
            "entry": review,
            "回执": _receipt(review),
            "凭据": _credential_note(review),
        }


@router.post("/reviews/{review_id}/recheck")
def recheck(review_id: int, payload: RecheckPayload) -> dict[str, Any]:
    """复核：复核人根据评估凭据对原审核能否继续签发给出结果。"""
    with store.edit(REVIEW_MODULE):
        review = _find_review(review_id)
        if review.get("status") != "已核对":
            raise HTTPException(409, "须先完成资料核对才能复核")
        snapshot = review.get("凭据快照") or {}
        basis = {
            "材料编号": review.get("材料编号"),
            "评估机构": snapshot.get("评估机构"),
            "可采储量": snapshot.get("可采储量"),
            "申请量": review.get("申请量"),
        }
        available = _parse_amount(snapshot.get("可采储量"))
        requested = _parse_amount(review.get("申请量"))
        sufficient = (
            available is not None and requested is not None and available >= requested
        )
        basis["可采量满足申请"] = sufficient
        if payload.结论 == "可签发" and not sufficient:
            raise HTTPException(409, "凭据可采储量不足以覆盖申请量，不能签发")
        passed = payload.结论 == "可签发"
        review["status"] = "复核通过" if passed else "复核不通过"
        review["abnormal"] = not passed
        review["复核"] = {
            "复核人": payload.复核人,
            "结论": payload.结论,
            "意见": payload.意见,
            "依据": basis,
        }
        return {
            "ok": True,
            "message": "复核通过，原审核可继续签发" if passed else "复核不予签发",
            "entry": review,
            "依据": basis,
            "回执": _receipt(review),
        }


@router.post("/reviews/{review_id}/issue")
def issue(review_id: int) -> dict[str, Any]:
    """签发许可：仅复核通过的审核可签发。"""
    with store.edit(REVIEW_MODULE):
        review = _find_review(review_id)
        if review.get("status") != "复核通过":
            raise HTTPException(409, "仅复核通过的审核可签发许可")
        review["status"] = "已签发"
        review["pending"] = False
        return {"ok": True, "message": "许可已签发", "entry": review, "回执": _receipt(review)}


@router.post("/reviews/{review_id}/supplement")
def supplement(review_id: int, payload: SupplementPayload) -> dict[str, Any]:
    """转补评：未签发的审核随更正待补，待补范围可再次送评。"""
    with store.edit(REVIEW_MODULE):
        review = _find_review(review_id)
        if review.get("status") not in REVIEW_OPEN:
            raise HTTPException(409, f"当前状态为「{review.get('status')}」，不能转为补评")
        review["status"] = "待补评"
        review["abnormal"] = True
        review["待补范围"] = payload.待补范围 or review.get("申请量")
        review["补评原因"] = payload.原因 or "评估凭据已更正"
        return {
            "ok": True,
            "message": f"已转为补评，待补范围 {review['待补范围']}，可再次送评",
            "entry": review,
            "回执": _receipt(review),
        }


@router.post("/reviews/{review_id}/reaccept")
def reaccept(review_id: int, payload: ReacceptPayload) -> dict[str, Any]:
    """重新受理：待补评的审核凭再次送评后的现行有效凭据重新进入核对。"""
    with store.edit(REVIEW_MODULE):
        review = _find_review(review_id)
        if review.get("status") != "待补评":
            raise HTTPException(409, "仅待补评的审核可重新受理")
        on = payload.审核日 or date.today()
        credential = store.find(RESERVE_MODULE, payload.凭据ID)
        if credential is None:
            raise HTTPException(404, f"评估凭据 {payload.凭据ID} 不存在")
        _ensure_credential(credential, review["矿区编号"], review["矿种"], on)
        review["凭据ID"] = credential["id"]
        review["材料编号"] = _material_no(credential)
        review["凭据快照"] = _snapshot(credential)
        review["审核日"] = on.isoformat()
        review["受理历史"].append({
            "受理日": on.isoformat(),
            "凭据ID": credential["id"],
            "材料编号": review["材料编号"],
        })
        review["待补范围"] = None
        review["复核"] = None
        review["status"] = "核对中"
        review["abnormal"] = False
        return {
            "ok": True,
            "message": f"已凭新的评估凭据重新受理，材料编号 {review['材料编号']}",
            "entry": review,
            "回执": _receipt(review),
        }


@router.post("/corrections", status_code=201)
def correct(payload: CorrectionPayload) -> dict[str, Any]:
    """评估更正：生成新版本，原凭据保留当时的可采储量与评估机构，状态转为已更正。"""
    if _parse_amount(payload.新可采储量) is None:
        raise HTTPException(409, "新可采储量需为「数字+单位」格式（如 48万吨）")
    with store.edit(RESERVE_MODULE):
        rows = store.rows(RESERVE_MODULE)
        old = store.find(RESERVE_MODULE, payload.凭据ID)
        if old is None:
            raise HTTPException(404, f"评估凭据 {payload.凭据ID} 不存在")
        if old.get("status") != "已确认":
            raise HTTPException(409, "仅已确认的评估报告可办理更正")
        if not old.get("报告编号"):
            old["报告编号"] = f"RES-{int(old['id']):04d}"
        if not old.get("版本"):
            old["版本"] = 1
        new_version = _version(old) + 1
        old["status"] = "已更正"
        old["pending"] = False
        old["被更正为版本"] = new_version
        new_row = {
            "id": max((int(row.get("id", 0)) for row in rows), default=0) + 1,
            "矿区编号": old.get("矿区编号"),
            "矿种": old.get("矿种"),
            "探明储量": old.get("探明储量"),
            "可采储量": payload.新可采储量,
            "评估日期": (payload.评估日期 or date.today()).isoformat(),
            "评估机构": payload.评估机构 or old.get("评估机构"),
            "有效期": payload.有效期 or old.get("有效期"),
            "报告编号": old["报告编号"],
            "版本": new_version,
            "更正说明": payload.更正说明,
            "更正自凭据": old["id"],
            "status": "待确认",
            "pending": True,
            "abnormal": False,
        }
        rows.append(new_row)
        return {
            "ok": True,
            "message": f"评估已更正为 {_material_no(new_row)}，原凭据仍保留当时结果",
            "原凭据": old,
            "新凭据": new_row,
        }
