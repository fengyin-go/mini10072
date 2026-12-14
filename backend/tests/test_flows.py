"""跨模块业务链路测试：每条用例都从一次用户操作追到下游单据的实际变化。

测试用独立的临时数据库，每个用例开始前重新灌一次示例数据，
这样断言看到的一定是本次操作产生的结果，而不是上一条用例的残留。
"""
from __future__ import annotations

import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

TMP_DIR = tempfile.mkdtemp(prefix="sterile-supply-tests-")
os.environ["WORKBENCH_DB"] = str(Path(TMP_DIR) / "workbench.sqlite3")

from app.routers.resource import (  # noqa: E402
    create_entry,
    entry_receipts,
    related_entries,
    run_action,
)
from app.schemas import ActionPayload, EntryPayload  # noqa: E402
from app.services import service_for  # noqa: E402
from app.store import store  # noqa: E402


class FlowTestCase(unittest.TestCase):
    DB_PATH = Path(TMP_DIR) / "workbench.sqlite3"

    def setUp(self) -> None:
        # 每次都删库重灌，保证断言只看到本条用例产生的变化。
        if self.DB_PATH.exists():
            self.DB_PATH.unlink()
        store.__init__(str(self.DB_PATH))

    def act(self, module: str, entry_id: int, action: str, **kwargs):
        return run_action(module, entry_id, ActionPayload(action=action, **kwargs))

    def ok(self, module: str, entry_id: int, action: str, **kwargs):
        result = self.act(module, entry_id, action, **kwargs)
        self.assertTrue(result.ok, f"{module}/{entry_id}/{action} 应成功：{result.message}")
        return result

    def refused(self, module: str, entry_id: int, action: str, **kwargs) -> str:
        result = self.act(module, entry_id, action, **kwargs)
        self.assertFalse(result.ok, f"{module}/{entry_id}/{action} 应被拒绝")
        return result.message

    def service(self, module: str):
        return service_for(module)

    def entry(self, module: str, field: str, value: str) -> dict:
        row = store.find_by(module, field, value)
        self.assertIsNotNone(row, f"{module} 里找不到 {field}={value}")
        return row


class WashAndSterilFlow(FlowTestCase):
    def test_pack_registers_wash_only_once(self):
        message = self.refused("pack", 5, "登记清洗", operator="周芸")
        self.assertIn("WASH-0001", message)

    def test_wash_completion_marks_pack_washed(self):
        self.ok("wash", 1, "开始清洗", operator="周芸")
        self.refused("wash", 1, "完成清洗", operator="周芸", values={"清洗时长": 10})
        self.ok("wash", 1, "完成清洗", operator="周芸", values={"清洗时长": 25})
        pack = self.entry("pack", "器械包编号", "PACK-0005")
        self.assertTrue(pack["清洗已完成"])
        self.assertEqual(pack["status"], "清洗中")

    def test_steril_requires_running_device_and_temperature(self):
        message = self.refused("steril", 1, "开始灭菌", operator="邓超", values={"设备编号": "DEV-0002"})
        self.assertIn("校验有效期", message)
        message = self.refused("steril", 1, "开始灭菌", operator="邓超", values={"设备编号": "DEV-0003"})
        self.assertIn("停机维护", message)
        message = self.refused("steril", 1, "开始灭菌", operator="邓超",
                               values={"设备编号": "DEV-0001", "灭菌温度": 100})
        self.assertIn("灭菌温度", message)

    def test_steril_completion_opens_monitoring_record(self):
        self.ok("steril", 1, "开始灭菌", operator="邓超", values={"设备编号": "DEV-0001"})
        self.ok("steril", 1, "完成灭菌", operator="邓超")
        waiting = [row for row in store.where("indicator", 批次编号="STER-0001")
                   if row["status"] == "待监测"]
        self.assertEqual(len(waiting), 1)

    def test_pack_release_needs_passed_monitoring(self):
        self.ok("steril", 1, "开始灭菌", operator="邓超", values={"设备编号": "DEV-0001"})
        self.ok("steril", 1, "完成灭菌", operator="邓超")
        message = self.refused("pack", 2, "完成灭菌", operator="罗敏")
        self.assertIn("监测", message)
        indicator = [row for row in store.where("indicator", 批次编号="STER-0001")
                     if row["status"] == "待监测"][0]
        self.ok("indicator", indicator["id"], "登记监测", operator="姜楠", values={"监测结果": "合格"})
        self.ok("pack", 2, "完成灭菌", operator="罗敏")
        pack = self.entry("pack", "器械包编号", "PACK-0002")
        self.assertEqual(pack["status"], "已灭菌")
        self.assertEqual(pack["灭菌批次编号"], "STER-0001")
        trace = self.entry("trace", "器械包编号", "PACK-0002")
        self.assertEqual(trace["status"], "待生成")
        expiry = self.entry("expiry", "器械包编号", "PACK-0002")
        batch = self.entry("steril", "批次编号", "STER-0001")
        expected = (date.fromisoformat(batch["灭菌日期"]) + timedelta(days=30)).isoformat()
        self.assertEqual(expiry["失效日期"], expected)


class TraceAndIssueFlow(FlowTestCase):
    def release_pack(self) -> None:
        self.ok("steril", 1, "开始灭菌", operator="邓超", values={"设备编号": "DEV-0001"})
        self.ok("steril", 1, "完成灭菌", operator="邓超")
        indicator = [row for row in store.where("indicator", 批次编号="STER-0001")
                     if row["status"] == "待监测"][0]
        self.ok("indicator", indicator["id"], "登记监测", operator="姜楠", values={"监测结果": "合格"})
        self.ok("pack", 2, "完成灭菌", operator="罗敏")

    def test_trace_generated_once_per_pack(self):
        self.release_pack()
        trace = self.entry("trace", "器械包编号", "PACK-0002")
        self.ok("trace", trace["id"], "生成追溯", operator="姜楠")
        again = self.entry("trace", "器械包编号", "PACK-0002")
        self.assertEqual(again["生成次数"], 1)
        message = self.refused("trace", trace["id"], "生成追溯", operator="姜楠")
        self.assertIn("已生成", message)

    def test_issue_needs_pack_out_of_store(self):
        self.release_pack()
        self.ok("trace", self.entry("trace", "器械包编号", "PACK-0002")["id"], "生成追溯", operator="姜楠")
        self.ok("request", 2, "审核通过", operator="护士长")
        issue = self.entry("issue", "器械包编号", "PACK-0002")
        self.assertEqual(issue["status"], "待发放")
        message = self.refused("issue", issue["id"], "确认发放", operator="秦朗")
        self.assertIn("出库", message)

    def test_full_issue_and_sign_chain(self):
        self.release_pack()
        self.ok("trace", self.entry("trace", "器械包编号", "PACK-0002")["id"], "生成追溯", operator="姜楠")
        self.ok("request", 2, "审核通过", operator="护士长")
        issue = self.entry("issue", "器械包编号", "PACK-0002")
        self.ok("slot", 3, "启用位置", operator="秦朗")
        self.ok("pack", 2, "发放器械包", operator="秦朗", values={"存放位置": "SLOT-0003"})
        self.assertEqual(self.entry("slot", "位置编号", "SLOT-0003")["已用数量"], 1)
        self.ok("issue", issue["id"], "确认发放", operator="秦朗")
        handover = self.entry("handover", "发放单号", issue["发放单号"])
        self.assertEqual(handover["status"], "待交接")
        self.refused("issue", issue["id"], "登记签收", operator="罗敏")
        self.ok("handover", handover["id"], "提交交接", operator="秦朗", values={"接收方": "罗敏"})
        self.refused("handover", handover["id"], "确认签收", operator="秦朗")
        self.ok("handover", handover["id"], "确认签收", operator="罗敏")
        self.ok("issue", issue["id"], "登记签收", operator="罗敏")
        self.assertEqual(self.entry("issue", "发放单号", issue["发放单号"])["签收人"], "罗敏")

    def test_expired_pack_cannot_leave_store(self):
        message = self.refused("pack", 7, "发放器械包", operator="秦朗", values={"存放位置": "SLOT-0001"})
        self.assertIn("失效日期", message)


class ClinicalUseFlow(FlowTestCase):
    def test_use_requires_signed_issue_and_live_trace(self):
        message = self.refused("use", 2, "登记使用", operator="沈静")
        self.assertIn("签收", message)

    def test_use_then_recycle_returns_pack(self):
        self.ok("use", 1, "登记回收", operator="沈静")
        pack = self.entry("pack", "器械包编号", "PACK-0001")
        self.assertEqual(pack["status"], "待清洗")
        self.assertEqual(pack["存放位置"], "")
        self.assertEqual(self.entry("slot", "位置编号", "SLOT-0001")["已用数量"], 1)

    def test_damage_report_creates_audit_record(self):
        self.ok("use", 1, "登记报损", operator="沈静", values={"报损原因": "器械包外包装破损"})
        pack = self.entry("pack", "器械包编号", "PACK-0001")
        self.assertTrue(pack["abnormal"])
        audits = [row for row in store.where("audit", 操作对象="USE-0001")]
        self.assertEqual(len(audits), 1)
        self.assertEqual(audits[0]["操作类型"], "登记报损")


class RecallFlow(FlowTestCase):
    def test_recall_freezes_trace_and_blocks_issue(self):
        self.ok("recall", 2, "发起召回", operator="姜楠")
        trace = self.entry("trace", "追溯编号", "TRC-0001")
        self.assertEqual(trace["status"], "已冻结")
        pack = self.entry("pack", "器械包编号", "PACK-0003")
        self.assertTrue(pack["召回标记"])
        message = self.refused("pack", 3, "发放器械包", operator="秦朗", values={"存放位置": "SLOT-0001"})
        self.assertIn("召回", message)

    def test_recall_close_restores_trace(self):
        self.ok("recall", 2, "发起召回", operator="姜楠")
        self.refused("recall", 2, "关闭召回", operator="姜楠")
        self.ok("recall", 2, "关闭召回", operator="姜楠", values={"关闭原因": "复检结果合格"})
        self.assertEqual(self.entry("trace", "追溯编号", "TRC-0001")["status"], "已生成")
        self.assertFalse(self.entry("pack", "器械包编号", "PACK-0003")["召回标记"])


class QualityAndDeviceFlow(FlowTestCase):
    def test_failed_sampling_marks_batch_and_opens_recall(self):
        self.ok("quality", 3, "判定不合格", operator="姜楠", values={"抽检结论": "不合格"})
        batch = self.entry("steril", "批次编号", "STER-0005")
        self.assertEqual(batch["status"], "已失败")
        recalls = [row for row in store.where("recall", 批次编号="STER-0005")
                   if row["status"] == "待发起"]
        self.assertEqual(len(recalls), 1)

    def test_device_maintenance_blocks_new_batch(self):
        self.ok("device", 1, "转入维护", operator="邓超", values={"维护原因": "例行保养"})
        message = self.refused("steril", 1, "开始灭菌", operator="邓超", values={"设备编号": "DEV-0001"})
        self.assertIn("停机维护", message)

    def test_department_cannot_stop_with_circulating_packs(self):
        message = self.refused("dept", 1, "停用科室", operator="护士长", values={"停用原因": "搬迁"})
        self.assertIn("器械包", message)


class InstrumentAndSlotFlow(FlowTestCase):
    def test_mark_repair_opens_order_and_scrap_updates_pack(self):
        self.ok("instrument", 5, "标记待检修", operator="吴刚", values={"检修原因": "刀柄松动"})
        order = self.entry("repair", "器械编号", "INS-0005")
        self.assertEqual(order["status"], "待检修")
        self.ok("repair", order["id"], "开始检修", operator="吴刚")
        self.ok("repair", order["id"], "判定报废", operator="吴刚", values={"检修结论": "无法修复"})
        self.assertEqual(self.entry("instrument", "器械编号", "INS-0005")["status"], "已报废")
        self.assertEqual(self.entry("pack", "器械包编号", "PACK-0005")["器械数量"], 1)

    def test_slot_cannot_stop_while_packs_stored(self):
        message = self.refused("slot", 1, "停用位置", operator="秦朗")
        self.assertIn("器械包", message)


class ReceiptAndVersionFlow(FlowTestCase):
    def test_same_request_key_only_applies_once(self):
        first = self.ok("wash", 1, "开始清洗", operator="周芸", request_key="REQ-1001")
        second = self.act("wash", 1, "开始清洗", operator="周芸", request_key="REQ-1001")
        self.assertTrue(second.ok)
        self.assertIn("重复请求", second.message)
        self.assertEqual(first.version, second.version)

    def test_stale_version_is_refused(self):
        message = self.refused("wash", 1, "开始清洗", operator="周芸", expected_version=7)
        self.assertIn("刷新", message)

    def test_receipts_and_related_are_readable(self):
        self.ok("wash", 1, "开始清洗", operator="周芸", request_key="REQ-1002")
        receipts = entry_receipts("wash", 1)
        self.assertEqual(len(receipts), 1)
        self.assertEqual(receipts[0]["action"], "开始清洗")
        related = related_entries("wash", 1)
        self.assertEqual(related[0]["module"], "pack")

    def test_create_entry_checks_required_fields(self):
        result = create_entry("dept", EntryPayload(values={"科室编号": "DEPT-0009"}))
        self.assertFalse(result.ok)
        self.assertIn("缺少必填字段", result.message)
        created = create_entry("dept", EntryPayload(
            values={"科室编号": "DEPT-0009", "科室名称": "麻醉科", "所在楼层": "4 楼",
                    "负责人": "苏航", "联系方式": "13800000009", "备注": ""},
            operator="护士长", request_key="NEW-DEPT"))
        self.assertTrue(created.ok)
        again = create_entry("dept", EntryPayload(
            values={"科室编号": "DEPT-0010", "科室名称": "麻醉科二区", "所在楼层": "4 楼",
                    "负责人": "苏航", "联系方式": "13800000010", "备注": ""},
            operator="护士长", request_key="NEW-DEPT"))
        self.assertTrue(again.ok)
        self.assertIn("重复请求", again.message)


if __name__ == "__main__":
    unittest.main()
