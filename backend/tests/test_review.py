"""方案审核依据流程：凭据视图、受理、更正、复核与补评的契约检查。

场景对应：审核员选中 52 万吨评估核对 50 万吨方案，未签发前评估机构更正为 48 万吨。
"""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app import store as store_module
from app.review_feature import (
    AcceptPayload,
    CorrectionPayload,
    ReacceptPayload,
    RecheckPayload,
    SupplementPayload,
    accept,
    check,
    correct,
    credentials,
    issue,
    reaccept,
    recheck,
    review_detail,
    supplement,
)
from app.services import service_for

ZONE = "ZONE-HN-002"
MINERAL = "钼矿"
# 种子数据：reserve id=2，ZONE-HN-002 钼矿，可采储量 52 万吨，已确认，有效期 2025-10-15至2028-10-14
SEED_CREDENTIAL = 2


class ReviewFlowTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            patch.dict(os.environ, {"WORKBENCH_DB": str(Path(temp) / "workbench.sqlite3")})
        )
        store_module.store.__init__()

    def accept_plan(self, plan_no, credential_id=SEED_CREDENTIAL, day="2026-12-01", amount="50万吨"):
        return accept(AcceptPayload(
            矿区编号=ZONE, 矿种=MINERAL, 方案编号=plan_no,
            申请量=amount, 审核日=day, 凭据ID=credential_id,
        ))

    def correct_to_48(self):
        return correct(CorrectionPayload(
            凭据ID=SEED_CREDENTIAL, 新可采储量="48万吨",
            评估日期="2026-12-02", 有效期="2026-12-02至2030-12-01",
            更正说明="复核实测储量下调",
        ))

    def test_credentials_view_lists_agency_amount_validity(self):
        result = credentials(矿区编号=ZONE, 矿种=MINERAL, 审核日="2026-12-01")
        self.assertEqual(result["total"], 1)
        item = result["items"][0]
        self.assertEqual(item["评估机构"], "河南省地质勘查院")
        self.assertEqual(item["可采储量"], "52万吨")
        self.assertEqual(item["有效期"], "2025-10-15至2028-10-14")
        self.assertEqual(item["材料编号"], "RES-0002-v1")
        self.assertTrue(item["可否受理"])

    def test_accept_writes_material_number_into_receipt(self):
        result = self.accept_plan("PLAN-HN-50W")
        self.assertEqual(result["entry"]["status"], "核对中")
        self.assertEqual(result["回执"]["材料编号"], "RES-0002-v1")
        self.assertEqual(result["回执"]["申请量"], "50万吨")

    def test_duplicate_accept_counts_credential_once(self):
        first = self.accept_plan("PLAN-HN-50W")
        again = accept(AcceptPayload(
            矿区编号=ZONE, 矿种=MINERAL, 方案编号="PLAN-HN-50W",
            申请量="50万吨", 审核日="2026-12-01", 凭据ID=3,
        ))
        self.assertEqual(again["entry"]["id"], first["entry"]["id"])
        self.assertEqual(again["回执"]["材料编号"], "RES-0002-v1")
        self.assertEqual(len(store_module.store.rows("plan_review")), 1)

    def test_acceptance_requires_valid_confirmed_credential(self):
        # 受理日超出有效期
        with self.assertRaises(HTTPException) as err:
            self.accept_plan("PLAN-EXPIRED", day="2029-06-01")
        self.assertEqual(err.exception.status_code, 409)
        # 凭据未确认（种子 id=4 为待确认）
        with self.assertRaises(HTTPException) as err:
            accept(AcceptPayload(
                矿区编号="ZONE-JX-004", 矿种="铜矿", 方案编号="PLAN-JX-01",
                申请量="10万吨", 审核日="2026-12-01", 凭据ID=4,
            ))
        self.assertEqual(err.exception.status_code, 409)
        # 凭据与方案矿种不符
        with self.assertRaises(HTTPException) as err:
            accept(AcceptPayload(
                矿区编号=ZONE, 矿种="铜矿", 方案编号="PLAN-MISMATCH",
                申请量="10万吨", 审核日="2026-12-01", 凭据ID=SEED_CREDENTIAL,
            ))
        self.assertEqual(err.exception.status_code, 409)
        # 凭据不存在
        with self.assertRaises(HTTPException) as err:
            self.accept_plan("PLAN-MISSING", credential_id=999)
        self.assertEqual(err.exception.status_code, 404)

    def test_correction_keeps_original_credential_queryable(self):
        correction = self.correct_to_48()
        old, new = correction["原凭据"], correction["新凭据"]
        # 原凭据仍能查出当时的可采储量和评估机构
        self.assertEqual(old["status"], "已更正")
        self.assertEqual(old["可采储量"], "52万吨")
        self.assertEqual(old["评估机构"], "河南省地质勘查院")
        # 补发报告是新版本且待确认，不能悄悄当成已核对过的材料
        self.assertEqual(new["版本"], 2)
        self.assertEqual(new["可采储量"], "48万吨")
        self.assertEqual(new["status"], "待确认")
        # 凭据视图按评估日排列并标出已更正
        view = credentials(矿区编号=ZONE, 矿种=MINERAL, 审核日="2026-12-03")
        self.assertEqual([i["材料编号"] for i in view["items"]], ["RES-0002-v1", "RES-0002-v2"])
        self.assertTrue(view["items"][0]["已更正"])
        self.assertFalse(view["items"][0]["可否受理"])
        self.assertFalse(view["items"][1]["可否受理"])

    def test_inflight_review_rechecks_on_accepted_basis(self):
        review_id = self.accept_plan("PLAN-HN-50W")["entry"]["id"]
        self.correct_to_48()
        # 经办继续完成原审核的资料核对
        checked = check(review_id)
        self.assertEqual(checked["entry"]["status"], "已核对")
        self.assertEqual(checked["凭据"]["凭据现状"], "已更正")
        self.assertEqual(checked["凭据"]["现行版本"]["可采储量"], "48万吨")
        # 凭已受理的依据复核：52 ≥ 50，原审核可继续签发
        rechecked = recheck(review_id, RecheckPayload(复核人="王复核", 结论="可签发"))
        self.assertEqual(rechecked["entry"]["status"], "复核通过")
        self.assertTrue(rechecked["依据"]["可采量满足申请"])
        self.assertEqual(issue(review_id)["entry"]["status"], "已签发")

    def test_corrected_old_report_rejected_for_new_applications(self):
        correction = self.correct_to_48()
        new_id = correction["新凭据"]["id"]
        # 新提交的 50 万吨申请不能使用已更正的旧报告
        with self.assertRaises(HTTPException) as err:
            self.accept_plan("PLAN-HN-50W-C", day="2026-12-03")
        self.assertEqual(err.exception.status_code, 409)
        # 补发报告未确认前同样不能受理
        with self.assertRaises(HTTPException) as err:
            self.accept_plan("PLAN-HN-50W-C", credential_id=new_id, day="2026-12-03")
        self.assertEqual(err.exception.status_code, 409)

    def test_supplement_then_reassess_scope(self):
        review_id = self.accept_plan("PLAN-HN-50W-B")["entry"]["id"]
        correction = self.correct_to_48()
        check(review_id)
        # 未签决定转为补评，待补范围默认申请量
        pending = supplement(review_id, SupplementPayload())
        self.assertEqual(pending["entry"]["status"], "待补评")
        self.assertEqual(pending["entry"]["待补范围"], "50万吨")
        # 待补评期间不能用已更正的旧报告重新受理
        with self.assertRaises(HTTPException) as err:
            reaccept(review_id, ReacceptPayload(凭据ID=SEED_CREDENTIAL, 审核日="2026-12-04"))
        self.assertEqual(err.exception.status_code, 409)
        # 待补范围再次送评：登记新评估并确认
        service = service_for("reserve")
        entry, missing = service.create_entry({
            "矿区编号": ZONE, "矿种": MINERAL, "探明储量": "90万吨",
            "可采储量": "55万吨", "评估日期": "2026-12-03",
            "评估机构": "河南省地质勘查院", "有效期": "2026-12-03至2031-12-02",
        })
        self.assertEqual(missing, [])
        service.run_action(entry["id"], "提交储量评估")
        # 凭新评估重新受理，材料编号更新并保留受理历史
        reopened = reaccept(review_id, ReacceptPayload(凭据ID=entry["id"], 审核日="2026-12-04"))
        self.assertEqual(reopened["entry"]["status"], "核对中")
        self.assertEqual(reopened["回执"]["材料编号"], f"RES-{entry['id']:04d}-v1")
        self.assertEqual(len(reopened["回执"]["受理历史"]), 2)
        check(review_id)
        rechecked = recheck(review_id, RecheckPayload(复核人="王复核", 结论="可签发"))
        self.assertEqual(rechecked["entry"]["status"], "复核通过")
        self.assertEqual(issue(review_id)["entry"]["status"], "已签发")

    def test_recheck_blocks_issuance_when_amount_insufficient(self):
        correction = self.correct_to_48()
        new_id = correction["新凭据"]["id"]
        service_for("reserve").run_action(new_id, "提交储量评估")
        review_id = self.accept_plan("PLAN-HN-50W-D", credential_id=new_id, day="2026-12-03")["entry"]["id"]
        check(review_id)
        # 更正后 48 < 50，复核不能给出可签发
        with self.assertRaises(HTTPException) as err:
            recheck(review_id, RecheckPayload(复核人="王复核", 结论="可签发"))
        self.assertEqual(err.exception.status_code, 409)
        rejected = recheck(review_id, RecheckPayload(复核人="王复核", 结论="不予签发", 意见="可采储量不足"))
        self.assertEqual(rejected["entry"]["status"], "复核不通过")
        self.assertFalse(rejected["依据"]["可采量满足申请"])
        # 复核不通过仍可转补评
        self.assertEqual(supplement(review_id, SupplementPayload())["entry"]["status"], "待补评")

    def test_detail_shows_receipt_and_credential_status(self):
        review_id = self.accept_plan("PLAN-HN-50W-E")["entry"]["id"]
        self.correct_to_48()
        detail = review_detail(review_id)
        self.assertEqual(detail["回执"]["材料编号"], "RES-0002-v1")
        self.assertEqual(detail["凭据"]["可采储量"], "52万吨")
        self.assertEqual(detail["凭据"]["现行版本"]["材料编号"], "RES-0002-v2")


if __name__ == "__main__":
    unittest.main()
