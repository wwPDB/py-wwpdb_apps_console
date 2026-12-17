##
# File: ConsoleTests.py
# Date:  28-Oct-2026
#
# Unit tests for the annotator batch console helpers (no live OneDep backends).
##
"""Test cases for wwpdb.apps.workmanager.console"""

import os
import shutil
import tempfile
import unittest

if __package__ is None or __package__ == "":
    from os import path
    import sys

    sys.path.append(path.dirname(path.dirname(path.abspath(__file__))))

from wwpdb.apps.console.console import actions, auth, catalog, depui_ops, jobs, ligmod_ops, transmod_ops
from wwpdb.apps.console.console.msg_ops import (
    _aggregate_notify_flags,
    _entry_shape,
    _truthy,
    _without_model_files,
)
from wwpdb.apps.console.console.status_ops import compute_extended_hold_date, preserved_annotator


class _FakeMio(object):
    def __init__(self, all_read=True, all_actioned=True, release=False, approval=False, notes=(False, False, False, 0)):
        self.all_read = all_read
        self.all_actioned = all_actioned
        self.release = release
        self.approval = approval
        self.notes = notes

    def areAllMsgsRead(self):
        return self.all_read

    def areAllMsgsActioned(self):
        return self.all_actioned

    def anyReleaseFlags(self):
        return self.release

    def anyUnactionApprovalWithoutCorrection(self):
        return self.approval

    def anyNotesExist(self):
        return self.notes


class _FakeSdb(object):
    def __init__(self, selected=None, class_files=None, last_instances=None):
        self.selected = list(selected or [])
        self.added = None
        self.removed = None
        self.class_files = dict(class_files or {})
        self.last_instances = dict(last_instances or {})
        self.comm_calls = []

    def getAnnoSelection(self, depositionids=None):
        wanted = list(depositionids or [])
        hits = [row for row in self.selected if row in wanted or (isinstance(row, dict) and row.get("dep_set_id") in wanted)]
        return hits

    def addToMyList(self, deposition_id, annotator):
        self.added = (deposition_id, annotator)
        self.selected.append(deposition_id)

    def removeFromMyList(self, deposition_id):
        self.removed = deposition_id
        self.selected = [row for row in self.selected if row != deposition_id]

    def getWfClassByID(self, classID=None):
        class_file = self.class_files.get(classID)
        if not class_file:
            return None
        return {"wf_class_id": classID, "class_file": class_file}

    def getLastWFInstance(self, depositionid=None, classid=None):
        return self.last_instances.get((depositionid, classid))

    def insertCommunicationCommand(self, depositionid=None, instid=None, classid=None, command=None, classname=None, dataversion=None):
        self.comm_calls.append(
            {
                "depositionid": depositionid,
                "instid": instid,
                "classid": classid,
                "command": command,
                "classname": classname,
                "dataversion": dataversion,
            }
        )
        return "OK"


class CatalogTests(unittest.TestCase):
    def testActionLabel(self):
        self.assertEqual(catalog.action_label("add_to_my_todo"), "Add to my TO DO")
        self.assertEqual(catalog.action_label("not-a-real-action"), "not-a-real-action")

    def testLevel2Choice(self):
        row, op = catalog.validate_level2_choice("ligmod", "run_ui")
        self.assertEqual(row["class_id"], "LigMod")
        self.assertEqual(op, "run_ui")
        self.assertRaises(ValueError, catalog.validate_level2_choice, "nope", "run")
        self.assertRaises(ValueError, catalog.validate_level2_choice, "ligmod", "jump")
        self.assertRaises(ValueError, catalog.validate_level2_choice, "valmod", "run_ui")

    def testMessageTemplate(self):
        row = catalog.validate_message_template("cmps_vldtn")
        self.assertEqual(row["context"], "vldtn")
        self.assertEqual(catalog.message_template_by_id("reminder")["id"], "cmps_reminder")
        self.assertRaises(ValueError, catalog.validate_message_template, "nope")

    def testHoldAndNotes(self):
        self.assertEqual(catalog.validate_hold_months("3"), "3")
        self.assertEqual(catalog.validate_hold_months("6"), "6")
        self.assertRaises(ValueError, catalog.validate_hold_months, "12")
        self.assertEqual(catalog.validate_notes_flag("enable"), "true")
        self.assertEqual(catalog.validate_notes_flag("disable"), "false")
        self.assertRaises(ValueError, catalog.validate_notes_flag, "maybe")
        self.assertEqual(catalog.validate_title_suppression("Y"), "Y")
        self.assertEqual(catalog.validate_title_suppression("n"), "N")
        self.assertRaises(ValueError, catalog.validate_title_suppression, "maybe")
        self.assertTrue(_truthy("yes"))
        self.assertFalse(_truthy("no"))

    def testAggregateNotifyFlags(self):
        # Unread + todo + annotator notes with flagging on → N T *
        mio = _FakeMio(all_read=False, all_actioned=False, notes=(True, True, False, 1))
        self.assertEqual(_aggregate_notify_flags(mio, True, False), "NT*")
        # Same state but notes flagging off → no yellow star
        self.assertEqual(_aggregate_notify_flags(mio, False, False), "NT")
        # Received messages already handled; notes on → just *
        mio2 = _FakeMio(notes=(True, True, False, 2))
        self.assertEqual(_aggregate_notify_flags(mio2, True, False), "*")
        # BMRB notes use the separate BMRB flagging gate
        mio3 = _FakeMio(notes=(True, True, True, 1))
        self.assertEqual(_aggregate_notify_flags(mio3, True, True), "*B")
        self.assertEqual(_aggregate_notify_flags(mio3, True, False), "*")


class JobTests(unittest.TestCase):
    def setUp(self):
        self.session_path = tempfile.mkdtemp(prefix="console-job-")

    def tearDown(self):
        shutil.rmtree(self.session_path, ignore_errors=True)

    def testParseIds(self):
        ids = jobs.parse_deposition_ids("D_1000000001, d1000000002 junk D_1000000001")
        self.assertEqual(ids, ["D_1000000001", "D_1000000002"])
        self.assertEqual(jobs.parse_deposition_ids(""), [])

    def testParseCcdPairs(self):
        pairs = jobs.parse_deposition_ccd_pairs(
            "D_1000000001,ATP,NAD\nd1000000002 NAD\nD_1000000001,GTP"
        )
        self.assertEqual(
            pairs,
            [("D_1000000001", ["ATP", "NAD", "GTP"]), ("D_1000000002", ["NAD"])],
        )
        self.assertEqual(jobs.parse_deposition_ccd_pairs(""), [])
        self.assertRaises(ValueError, jobs.parse_deposition_ccd_pairs, "D_1000000001")
        self.assertRaises(ValueError, jobs.parse_deposition_ccd_pairs, "D_1000000001,!!!")

    def testJobLifecycle(self):
        progress = jobs.new_job(self.session_path, "add_to_my_todo", "DH", ["D_1000000001", "D_1000000002"])
        job_id = progress["job_id"]
        self.assertEqual(progress["waiting"], 2)
        jobs.set_row(self.session_path, job_id, "D_1000000001", "ok")
        jobs.set_row(self.session_path, job_id, "D_1000000002", "failed", "boom")
        jobs.append_log(self.session_path, job_id, "hello")
        jobs.finish_job(self.session_path, job_id, status="done")
        loaded = jobs.load_progress(self.session_path, job_id)
        self.assertEqual(loaded["ok"], 1)
        self.assertEqual(loaded["failed"], 1)
        self.assertEqual(loaded["status"], "done")
        self.assertTrue(jobs.request_cancel(self.session_path, job_id))
        self.assertTrue(jobs.cancel_requested(self.session_path, job_id))
        self.assertIsNone(jobs.load_progress(self.session_path, "missing"))
        self.assertFalse(jobs.request_cancel(self.session_path, "missing"))


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.session_path = tempfile.mkdtemp(prefix="console-auth-")

    def tearDown(self):
        shutil.rmtree(self.session_path, ignore_errors=True)

    def testGroupAndSession(self):
        self.assertTrue(auth.group_allowed({"code": "ann"}))
        self.assertFalse(auth.group_allowed({"code": "DEP"}))
        stored = auth.write_auth(self.session_path, {"user_name": "dh", "initials": "DH", "code": "ANN", "first_name": "D", "last_name": "H"})
        self.assertEqual(stored["annotator"], "DH")
        self.assertEqual(auth.require_console_user(self.session_path, "DH")["annotator"], "DH")
        self.assertRaises(ValueError, auth.require_console_user, self.session_path, "XX")
        auth.clear_auth(self.session_path)
        self.assertRaises(ValueError, auth.require_console_user, self.session_path, "DH")


class StatusHelperTests(unittest.TestCase):
    def testPreservedAnnotatorKeepsSiteOwner(self):
        self.assertEqual(preserved_annotator({"annotator_initials": "EBI"}, "DH"), "EBI")
        self.assertEqual(preserved_annotator({"annotator_initials": "DH"}, "XX"), "DH")
        self.assertEqual(preserved_annotator({"annotator_initials": ""}, "DH"), "DH")
        self.assertEqual(preserved_annotator({"annotator_initials": "."}, "DH"), "DH")
        self.assertEqual(preserved_annotator({}, "DH"), "DH")

    def testAuthRemoveFromTodoDefaultIsPdbeOnly(self):
        self.assertTrue(catalog.default_auth_remove_from_todo("PDBE_PROD"))
        self.assertTrue(catalog.default_auth_remove_from_todo("pdbe_dev"))
        self.assertFalse(catalog.default_auth_remove_from_todo("WWPDB_DEPLOY_PRODUCTION_RU"))
        self.assertFalse(catalog.default_auth_remove_from_todo(""))

    def testHoldDate(self):
        self.assertEqual(compute_extended_hold_date("2020-01-15", 3), "2021-04-15")
        self.assertEqual(compute_extended_hold_date("2020-01-31", 3), "2021-05-01")
        self.assertRaises(ValueError, compute_extended_hold_date, "", 3)
        self.assertRaises(ValueError, compute_extended_hold_date, "2020-01-15", "x")
        self.assertRaises(ValueError, compute_extended_hold_date, "not-a-date", 3)


class MessageHelperTests(unittest.TestCase):
    def testMapOnlyShape(self):
        em, map_only, both = _entry_shape({"em_entry": "true", "maponly": "true", "mapandmodel": "false", "pdb_id": "[PDBID NOT AVAIL]"})
        self.assertEqual((em, map_only, both), (True, True, False))
        em, map_only, both = _entry_shape({"em_entry": "true", "maponly": "false", "mapandmodel": "true", "pdb_id": "9abc"})
        self.assertEqual((em, map_only, both), (True, False, True))
        self.assertEqual(_without_model_files(["model", "em-volume", "model_pdb", "em-volume-header"]), ["em-volume", "em-volume-header"])

    def testXrayIsNotMapOnly(self):
        em, map_only, both = _entry_shape({"em_entry": "false", "maponly": "false", "pdb_id": "9xyz"})
        self.assertEqual((em, map_only, both), (False, False, False))


class ActionTests(unittest.TestCase):
    def testAddRemoveTodo(self):
        sdb = _FakeSdb()
        self.assertEqual(actions.run_add_to_my_todo(sdb, "D_1000000001", "DH"), "added to TO DO")
        self.assertEqual(actions.run_add_to_my_todo(sdb, "D_1000000001", "DH"), "already on TO DO")
        self.assertEqual(actions.run_remove_from_my_todo(sdb, "D_1000000001", "DH"), "removed from TO DO")
        self.assertEqual(actions.run_remove_from_my_todo(sdb, "D_1000000001", "DH"), "not on TO DO")

    def testLevel2RunUiUsesNoneInstanceWhenNoPriorUiRun(self):
        # Mimics first-time Run+UI: no AnnModUI wf_instance yet.
        sdb = _FakeSdb(class_files={"AnnModUI": "AnnotateModuleUI.xml"})
        row = catalog.level2_module_by_id("annmod")
        detail = actions.run_level2(sdb, "D_8000214963", row, "run_ui")
        self.assertEqual(detail, "queued Run+UI AnnModUI")
        self.assertEqual(len(sdb.comm_calls), 1)
        call = sdb.comm_calls[0]
        self.assertEqual(call["classid"], "AnnModUI")
        self.assertEqual(call["classname"], "AnnotateModuleUI.xml")
        self.assertEqual(call["command"], "restartGoWF")
        self.assertEqual(call["dataversion"], "latest")
        self.assertEqual(call["instid"], "None")

    def testLevel2RunUsesPriorInstanceWhenPresent(self):
        sdb = _FakeSdb(
            class_files={"AnnMod": "AnnotateModule.xml"},
            last_instances={("D_8000214963", "AnnMod"): {"wf_inst_id": "W_017"}},
        )
        row = catalog.level2_module_by_id("annmod")
        detail = actions.run_level2(sdb, "D_8000214963", row, "run")
        self.assertEqual(detail, "queued Run AnnMod")
        self.assertEqual(sdb.comm_calls[0]["instid"], "W_017")

    def testDepuiActionsAreImplemented(self):
        for action_id in (
            catalog.ACTION_COMPLETE_DEPUI_SUBMISSION,
            catalog.ACTION_COMPLETE_DEPUI_SUBMISSION_WITH_CCD,
            catalog.ACTION_SUPPRESS_TITLE_AUTHORS,
            catalog.ACTION_ACCEPT_ASSEMBLIES,
            catalog.ACTION_DECLARE_LIGAND_OF_INTEREST,
            catalog.ACTION_RESOLVE_LIGAND_MISMATCHES,
            catalog.ACTION_DOWNLOAD_PRELIMINARY_VALIDATION,
            catalog.ACTION_ACCEPT_PRELIMINARY_VALIDATION,
            catalog.ACTION_ACCEPT_TERMS,
            catalog.ACTION_RECALCULATE_DEPUI_PROGRESS,
            catalog.ACTION_SUBMIT_DEPOSITION,
        ):
            self.assertIn(action_id, catalog.IMPLEMENTED_ACTION_IDS)
            self.assertTrue(catalog.action_label(action_id))
        self.assertEqual(
            catalog.CCD_PAIR_ACTION_IDS,
            frozenset(
                (
                    catalog.ACTION_COMPLETE_DEPUI_SUBMISSION_WITH_CCD,
                    catalog.ACTION_DECLARE_LIGAND_OF_INTEREST,
                )
            ),
        )


class DepuiOpsTests(unittest.TestCase):
    def setUp(self):
        self.pickle_root = tempfile.mkdtemp(prefix="console-depui-")
        self._real_pickle_path = depui_ops._pickle_path  # pylint: disable=protected-access

        def fake_pickle_path(deposition_id, pickle_file):
            pickle_file_path = os.path.join(self.pickle_root, str(deposition_id), pickle_file)
            parent = os.path.dirname(pickle_file_path)
            if not os.path.isdir(parent):
                os.makedirs(parent)
            return pickle_file_path

        depui_ops._pickle_path = fake_pickle_path  # pylint: disable=protected-access

    def tearDown(self):
        depui_ops._pickle_path = self._real_pickle_path  # pylint: disable=protected-access
        shutil.rmtree(self.pickle_root, ignore_errors=True)

    def testAllowAndBlockSubmitSkipWhenAlreadyInState(self):
        self.assertEqual(depui_ops.run_allow_submit("D_1", "DH"), "allowed submit")
        self.assertEqual(depui_ops.run_allow_submit("D_1", "DH"), "already allowed submit")
        self.assertEqual(depui_ops.run_block_submit("D_1", "DH"), "blocked submit")
        self.assertEqual(depui_ops.run_block_submit("D_1", "DH"), "already blocked submit")

    def testAllowAndPreventUploadSkipWhenAlreadyInState(self):
        self.assertEqual(depui_ops.run_allow_upload("D_2", "DH"), "allowed upload")
        self.assertEqual(depui_ops.run_allow_upload("D_2", "DH"), "already allowed upload")
        self.assertEqual(depui_ops.run_prevent_upload("D_2", "DH"), "prevented upload")
        self.assertEqual(depui_ops.run_prevent_upload("D_2", "DH"), "already prevented upload")

    def testCatalogLabelsForDepuiActions(self):
        self.assertEqual(catalog.action_label("allow_submit"), "Allow submit")
        self.assertEqual(catalog.action_label("block_submit"), "Block submit")
        self.assertEqual(catalog.action_label("allow_upload"), "Allow upload")
        self.assertEqual(catalog.action_label("prevent_upload"), "Prevent upload")
        self.assertEqual(catalog.action_label("rerun_depwf"), "Rerun depWF")
        for action_id in (
            "allow_submit",
            "block_submit",
            "allow_upload",
            "prevent_upload",
            "rerun_depwf",
        ):
            self.assertIn(action_id, catalog.IMPLEMENTED_ACTION_IDS)


class _FakeSummaryCif(object):
    def __init__(self, inst_ids, match_results):
        self._inst_ids = list(inst_ids)
        self._match_results = match_results

    def getAllInstIds(self):
        return list(self._inst_ids)

    def getMatchResult(self, inst_id):
        return self._match_results.get(inst_id, {})


class TransmodOpsTests(unittest.TestCase):
    def testCatalogLabelAndImplemented(self):
        self.assertEqual(
            catalog.action_label("transmod_merge_match_and_finish"),
            "Open TransMod, merge MATCH-modified residues, and Finish",
        )
        self.assertIn("transmod_merge_match_and_finish", catalog.IMPLEMENTED_ACTION_IDS)

    def testSelectExactMergeMatchesNothingToMerge(self):
        summary = _FakeSummaryCif(["polymer_1", "A_BME_1"], {})
        selections, multi, count = transmod_ops.select_exact_merge_matches(summary)
        self.assertEqual(selections, [])
        self.assertEqual(multi, [])
        self.assertEqual(count, 0)

    def testSelectExactMergeMatchesUniqueMatch(self):
        summary = _FakeSummaryCif(
            ["merge_1", "merge_2"],
            {
                "merge_1": {
                    "graph": [
                        {"ccid": "CME", "value": "match"},
                        {"ccid": "XXX", "value": "CLOSE MATCH"},
                    ]
                },
                "merge_2": {"graph": [{"ccid": "CME", "value": "SUBSTRUCTURE"}]},
            },
        )
        selections, multi, count = transmod_ops.select_exact_merge_matches(summary)
        self.assertEqual(selections, [{"instid": "merge_1", "ccid": "CME"}])
        self.assertEqual(multi, [])
        self.assertEqual(count, 2)

    def testSelectExactMergeMatchesSkipsMultipleExact(self):
        summary = _FakeSummaryCif(
            ["merge_1"],
            {
                "merge_1": {
                    "graph": [
                        {"ccid": "CME", "value": "MATCH"},
                        {"ccid": "CME", "value": "match"},
                    ]
                }
            },
        )
        selections, multi, count = transmod_ops.select_exact_merge_matches(summary)
        self.assertEqual(selections, [])
        self.assertEqual(multi, ["merge_1"])
        self.assertEqual(count, 1)

    def testFormatResultMessages(self):
        self.assertEqual(
            transmod_ops._format_result("TransMod", "W_001", [], [], 0),  # pylint: disable=protected-access
            "nothing to merge; finished TransMod W_001",
        )
        self.assertEqual(
            transmod_ops._format_result("TransMod", "W_001", [], [], 2),  # pylint: disable=protected-access
            "no match detected; finished TransMod W_001",
        )
        self.assertEqual(
            transmod_ops._format_result(  # pylint: disable=protected-access
                "TransModUI",
                "W_002",
                [{"instid": "merge_1", "ccid": "CME"}, {"instid": "merge_2", "ccid": "CME"}],
                ["merge_3"],
                3,
            ),
            "merged 2 residue pair(s) (CME); skipped 1 instance(s) with multiple MATCH hits (merge_3); finished TransModUI W_002",
        )


class _FakeLigModStore(object):
    def __init__(self, auth_by_inst, annot_by_inst, hits_by_inst):
        self._auth = dict(auth_by_inst)
        self._annot = dict(annot_by_inst)
        self._hits = dict(hits_by_inst)

    def getAuthAssignmentKeys(self):
        return sorted(self._auth.keys())

    def getAuthAssignment(self, inst_id):
        return self._auth.get(inst_id)

    def getAnnotAssignment(self, inst_id):
        return self._annot.get(inst_id)

    def getTopHitsList(self, inst_id):
        return list(self._hits.get(inst_id) or [])


class LigmodOpsTests(unittest.TestCase):
    def testCatalogLabelAndImplemented(self):
        self.assertEqual(
            catalog.action_label("ligmod_assign_as_is"),
            "Open LigMod, assign all ligands as is, and Finish",
        )
        self.assertIn("ligmod_assign_as_is", catalog.IMPLEMENTED_ACTION_IDS)

    def testUnassignedGroupsSkipsAlreadyAssigned(self):
        store = _FakeLigModStore(
            {"A_1_A1LFQ": "A1LFQ", "A_2_A1LFQ": "A1LFQ", "A_1_ATP": "ATP"},
            {"A_1_A1LFQ": "Not Assigned", "A_2_A1LFQ": "A1LFQ", "A_1_ATP": "Not Assigned"},
            {},
        )
        groups = ligmod_ops.unassigned_groups(store)
        self.assertEqual(groups, {"A1LFQ": ["A_1_A1LFQ"], "ATP": ["A_1_ATP"]})

    def testCcdInTopHits(self):
        store = _FakeLigModStore(
            {},
            {},
            {
                "A_1": [("A1LFQ", "100", "n.a."), ("ATP", "90", "n.a.")],
                "A_2": [("ATP", "80", "n.a.")],
            },
        )
        self.assertTrue(ligmod_ops.ccd_in_top_hits(store, ["A_1"], "A1LFQ"))
        self.assertFalse(ligmod_ops.ccd_in_top_hits(store, ["A_1", "A_2"], "A1LFQ"))
        self.assertEqual(ligmod_ops.offered_hit_ids(store, ["A_1", "A_2"]), ["A1LFQ", "ATP"])

    def testFormatResultMessages(self):
        self.assertEqual(
            ligmod_ops._format_result("LigMod", "W_001", [], []),  # pylint: disable=protected-access
            "nothing to assign; finished LigMod W_001",
        )
        self.assertEqual(
            ligmod_ops._format_result("LigMod", "W_001", ["A1LFQ", "ATP"], []),  # pylint: disable=protected-access
            "assigned 2 group(s) as-is (A1LFQ, ATP); finished LigMod W_001",
        )
        self.assertEqual(
            ligmod_ops._format_result("LigModUI", "W_002", ["A1LFQ"], ["A1LFQ"]),  # pylint: disable=protected-access
            "assigned 1 group(s) as-is (A1LFQ); force-assigned 1 (A1LFQ); finished LigModUI W_002",
        )


if __name__ == "__main__":
    unittest.main()
