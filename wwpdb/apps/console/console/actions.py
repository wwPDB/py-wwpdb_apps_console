##
# File:  actions.py
# Date:  28-Oct-2026
##
"""Per-deposition backends for console actions (To Do, Level 2, Status, Communication, AnnMod, SeqMod, TransMod, DepUI)."""

from wwpdb.apps.console.console import catalog


def _level2_class_id(module_row, operation):
    class_id = module_row["class_id"]
    if operation == "run_ui":
        return class_id + "UI"
    return class_id


def _level2_class_file(sdb, class_id, operation):
    class_info = sdb.getWfClassByID(classID=class_id)
    if not class_info or not class_info.get("class_file"):
        raise ValueError("Unknown workflow class '%s'." % class_id)
    class_file = str(class_info["class_file"])
    if operation == "restart":
        if class_file.find(".bf.xml") < 0:
            class_file = "Annotation.bf.xml:" + str(class_id)
    return class_file


def run_add_to_my_todo(sdb, deposition_id, annotator):
    existing = sdb.getAnnoSelection(depositionids=[deposition_id])
    if existing:
        return "already on TO DO"
    sdb.addToMyList(deposition_id, annotator)
    return "added to TO DO"


def run_remove_from_my_todo(sdb, deposition_id, annotator):  # pylint: disable=unused-argument
    existing = sdb.getAnnoSelection(depositionids=[deposition_id])
    if not existing:
        return "not on TO DO"
    sdb.removeFromMyList(deposition_id)
    return "removed from TO DO"


def run_level2(sdb, deposition_id, module_row, operation):
    class_id = _level2_class_id(module_row, operation)
    class_file = _level2_class_file(sdb, class_id, operation)
    # communication.parent_wf_inst_id is NOT NULL. WFM Level 2 Run / Run+UI /
    # Restart buttons always pass the literal string "None"; omitting it (Python
    # None) makes insertCommunicationCommand write Null and the UPDATE fails
    # with "Start Annotate workflow failed." That hits Run+UI hardest because
    # *UI classes usually have no prior wf_instance row.
    instance_id = "None"
    last = sdb.getLastWFInstance(depositionid=deposition_id, classid=class_id)
    if last and last.get("wf_inst_id"):
        instance_id = last["wf_inst_id"]
    msg = sdb.insertCommunicationCommand(
        depositionid=deposition_id,
        instid=instance_id,
        classid=class_id,
        command="restartGoWF",
        classname=class_file,
        dataversion="latest",
    )
    if msg != "OK":
        raise ValueError(msg or "Failed to queue workflow command.")
    op_label = "Run+UI" if operation == "run_ui" else ("Restart" if operation == "restart" else "Run")
    return "queued %s %s" % (op_label, class_id)


def run_action(site_id, action_id, deposition_id, annotator, extra, verbose=False, log=None, req_obj=None):
    from wwpdb.apps.workmanager.db_access.StatusDbApi import StatusDbApi

    sdb = StatusDbApi(siteId=site_id, verbose=verbose, log=log)
    if action_id == catalog.ACTION_ADD_TO_MY_TODO:
        return run_add_to_my_todo(sdb, deposition_id, annotator)
    if action_id == catalog.ACTION_REMOVE_FROM_MY_TODO:
        return run_remove_from_my_todo(sdb, deposition_id, annotator)
    if action_id == catalog.ACTION_RUN_OR_RESTART_LEVEL2_MODULE:
        module_row, operation = catalog.validate_level2_choice(
            (extra or {}).get("level2_module"),
            (extra or {}).get("level2_operation"),
        )
        return run_level2(sdb, deposition_id, module_row, operation)
    if action_id in (
        catalog.ACTION_RELOAD_DATA_FILE,
        catalog.ACTION_EXTEND_HOLD_DATE,
        catalog.ACTION_SET_AUTH_VALIDATION_LETTER,
        catalog.ACTION_SEND_TEMPLATE_MESSAGE,
        catalog.ACTION_ADD_INTERNAL_NOTE,
        catalog.ACTION_SET_INTERNAL_NOTES_FLAG,
        catalog.ACTION_ANNMOD_FINISH,
        catalog.ACTION_ANNMOD_ASSIGN_ALL_MONOMERS,
        catalog.ACTION_ANNMOD_ASSIGN_WHOLE_MOLECULE,
        catalog.ACTION_SEQMOD_SAVE_AND_DONE,
        catalog.ACTION_TRANSMOD_MERGE_MATCH_AND_FINISH,
        catalog.ACTION_LIGMOD_ASSIGN_AS_IS,
    ):
        if req_obj is None:
            raise ValueError("This action needs a Work Manager session.")
    if action_id == catalog.ACTION_RELOAD_DATA_FILE:
        from wwpdb.apps.console.console import status_ops

        return status_ops.run_reload(req_obj, deposition_id, annotator, verbose=verbose, log=log)
    if action_id == catalog.ACTION_EXTEND_HOLD_DATE:
        from wwpdb.apps.console.console import status_ops

        return status_ops.run_extend_hold(req_obj, deposition_id, annotator, extra, verbose=verbose, log=log)
    if action_id == catalog.ACTION_SET_AUTH_VALIDATION_LETTER:
        from wwpdb.apps.console.console import status_ops

        return status_ops.run_set_auth(req_obj, deposition_id, annotator, extra, verbose=verbose, log=log)
    if action_id == catalog.ACTION_SEND_TEMPLATE_MESSAGE:
        from wwpdb.apps.console.console import msg_ops

        return msg_ops.send_template(
            req_obj, deposition_id, annotator, (extra or {}).get("message_template_id"), verbose=verbose, log=log
        )
    if action_id == catalog.ACTION_ADD_INTERNAL_NOTE:
        from wwpdb.apps.console.console import msg_ops

        return msg_ops.add_internal_note(req_obj, deposition_id, annotator, extra, verbose=verbose, log=log)
    if action_id == catalog.ACTION_SET_INTERNAL_NOTES_FLAG:
        from wwpdb.apps.console.console import msg_ops

        return msg_ops.set_notes_flag(req_obj, deposition_id, annotator, extra, verbose=verbose, log=log)
    if action_id == catalog.ACTION_ANNMOD_FINISH:
        from wwpdb.apps.console.console import annmod_ops

        return annmod_ops.run_open_and_finish(req_obj, deposition_id, annotator, extra=None, verbose=verbose, log=log)
    if action_id == catalog.ACTION_ANNMOD_ASSIGN_ALL_MONOMERS:
        from wwpdb.apps.console.console import annmod_ops

        extra_ann = dict(extra or {})
        extra_ann["assign_all_monomers"] = True
        return annmod_ops.run_open_and_finish(
            req_obj, deposition_id, annotator, extra=extra_ann, verbose=verbose, log=log
        )
    if action_id == catalog.ACTION_ANNMOD_ASSIGN_WHOLE_MOLECULE:
        from wwpdb.apps.console.console import annmod_ops

        extra_ann = dict(extra or {})
        extra_ann["assign_whole_molecule"] = True
        return annmod_ops.run_open_and_finish(
            req_obj, deposition_id, annotator, extra=extra_ann, verbose=verbose, log=log
        )
    if action_id == catalog.ACTION_SEQMOD_SAVE_AND_DONE:
        from wwpdb.apps.console.console import seqmod_ops

        return seqmod_ops.run_save_and_done(req_obj, deposition_id, annotator, verbose=verbose, log=log)
    if action_id == catalog.ACTION_TRANSMOD_MERGE_MATCH_AND_FINISH:
        from wwpdb.apps.console.console import transmod_ops

        return transmod_ops.run_merge_match_and_finish(
            req_obj, deposition_id, annotator, verbose=verbose, log=log
        )
    if action_id == catalog.ACTION_LIGMOD_ASSIGN_AS_IS:
        from wwpdb.apps.console.console import ligmod_ops

        return ligmod_ops.run_assign_as_is(
            req_obj, deposition_id, annotator, extra=extra, verbose=verbose, log=log
        )
    if action_id == catalog.ACTION_ALLOW_SUBMIT:
        from wwpdb.apps.console.console import depui_ops

        return depui_ops.run_allow_submit(deposition_id, annotator, verbose=verbose, log=log)
    if action_id == catalog.ACTION_BLOCK_SUBMIT:
        from wwpdb.apps.console.console import depui_ops

        return depui_ops.run_block_submit(deposition_id, annotator, verbose=verbose, log=log)
    if action_id == catalog.ACTION_ALLOW_UPLOAD:
        from wwpdb.apps.console.console import depui_ops

        return depui_ops.run_allow_upload(deposition_id, annotator, verbose=verbose, log=log)
    if action_id == catalog.ACTION_PREVENT_UPLOAD:
        from wwpdb.apps.console.console import depui_ops

        return depui_ops.run_prevent_upload(deposition_id, annotator, verbose=verbose, log=log)
    if action_id == catalog.ACTION_RERUN_DEPWF:
        from wwpdb.apps.console.console import depui_ops

        return depui_ops.run_rerun_depwf(deposition_id, annotator, verbose=verbose, log=log)
    if action_id in (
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
        from wwpdb.apps.console.console import depui_ops

        if action_id == catalog.ACTION_SUPPRESS_TITLE_AUTHORS:
            return depui_ops.run_suppress_title_authors(
                deposition_id,
                value=(extra or {}).get("title_suppression") or "Y",
                verbose=verbose,
                log=log,
            )
        if action_id == catalog.ACTION_ACCEPT_ASSEMBLIES:
            return depui_ops.run_accept_assemblies(deposition_id, verbose=verbose, log=log)
        if action_id == catalog.ACTION_DECLARE_LIGAND_OF_INTEREST:
            codes = depui_ops.ccd_ids_for_deposition(extra, deposition_id)
            return depui_ops.run_declare_ligand_of_interest(
                deposition_id, codes, verbose=verbose, log=log
            )
        if action_id == catalog.ACTION_RESOLVE_LIGAND_MISMATCHES:
            return depui_ops.run_resolve_ligand_mismatches(
                deposition_id, verbose=verbose, log=log
            )
        if action_id == catalog.ACTION_DOWNLOAD_PRELIMINARY_VALIDATION:
            return depui_ops.run_download_preliminary_validation(deposition_id, verbose=verbose, log=log)
        if action_id == catalog.ACTION_ACCEPT_PRELIMINARY_VALIDATION:
            return depui_ops.run_accept_preliminary_validation(deposition_id, verbose=verbose, log=log)
        if action_id == catalog.ACTION_ACCEPT_TERMS:
            return depui_ops.run_accept_terms(deposition_id, verbose=verbose, log=log)
        if action_id == catalog.ACTION_RECALCULATE_DEPUI_PROGRESS:
            return depui_ops.run_recalculate_progress(deposition_id, verbose=verbose, log=log)
        if action_id == catalog.ACTION_SUBMIT_DEPOSITION:
            return depui_ops.run_submit_deposition(deposition_id, verbose=verbose, log=log)
        if action_id == catalog.ACTION_COMPLETE_DEPUI_SUBMISSION:
            return depui_ops.run_complete_and_submit(
                deposition_id, skip_ligands=True, verbose=verbose, log=log
            )
        codes = depui_ops.ccd_ids_for_deposition(extra, deposition_id)
        return depui_ops.run_complete_and_submit(
            deposition_id, ccd_ids=codes, skip_ligands=False, verbose=verbose, log=log
        )
    raise ValueError("Unknown or not-yet-implemented action.")
