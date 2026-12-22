# Tool compatibility

Results of live runs on AutoCAD 2027 with synthetic drawings, made on the development build
this package was created from. The packaged version passed a shorter live
run (two overlapping sessions, 22 December 2026).
*Live pass* means at least one real call succeeded; it does not cover every argument.

- 258 upstream tools: 215 in the standard tier, 15 more with `--advanced`, 28 refused.
- Plus 8 session tools (10 with `--advanced`), so clients see 223 or 240 tools.
- "Refused (verified)" means the refusal itself was also exercised live.

## Standard tier, core drawing tools

| Tool | Status | Note |
| --- | --- | --- |
| `analysis_bounding_box` | live pass |  |
| `analysis_entity_stats` | live pass |  |
| `analysis_find_in_region` | live pass |  |
| `analysis_layer_stats` | live pass |  |
| `analysis_list_properties` | live pass |  |
| `analysis_measure_area` | live pass |  |
| `analysis_measure_distance` | live pass |  |
| `analysis_measure_entity` | live pass |  |
| `analysis_select_by_layer` | live pass |  |
| `analysis_select_by_type` | live pass |  |
| `block_create_from_entities` | live pass |  |
| `block_define` | live pass |  |
| `block_explode` | live pass |  |
| `block_find_references` | live pass |  |
| `block_get_attributes` | live pass |  |
| `block_insert` | live pass |  |
| `block_list` | live pass |  |
| `block_set_attributes` | live pass |  |
| `boundary_from_entities` | unsupported | AutoCAD ActiveX has no equivalent |
| `centre_marks` | live pass |  |
| `construction_clear` | live pass |  |
| `construction_xline` | live pass |  |
| `dimension_aligned` | live pass |  |
| `dimension_angular` | live pass |  |
| `dimension_auto` | live pass |  |
| `dimension_diameter` | live pass |  |
| `dimension_linear` | live pass |  |
| `dimension_radius` | live pass |  |
| `dimstyle_create` | live pass |  |
| `dimstyle_list` | live pass |  |
| `dimstyle_modify` | live pass |  |
| `dimstyle_set_current` | live pass |  |
| `document_list` | live pass |  |
| `drawing_info` | live pass |  |
| `drawing_properties_get` | live pass |  |
| `drawing_properties_set` | live pass |  |
| `drawing_save` | live pass |  |
| `entity_array_polar` | live pass |  |
| `entity_array_rectangular` | live pass |  |
| `entity_batch_create` | live pass |  |
| `entity_batch_modify` | live pass |  |
| `entity_change_space` | unsupported | AutoCAD ActiveX has no change-space member |
| `entity_copy` | live pass |  |
| `entity_create_arc` | live pass |  |
| `entity_create_block_ref` | live pass |  |
| `entity_create_circle` | live pass |  |
| `entity_create_ellipse` | live pass |  |
| `entity_create_hatch` | live pass |  |
| `entity_create_line` | live pass |  |
| `entity_create_mtext` | live pass |  |
| `entity_create_point` | live pass |  |
| `entity_create_polyline` | live pass |  |
| `entity_create_rectangle` | live pass |  |
| `entity_create_revcloud` | unsupported | AutoCAD ActiveX has no revision-cloud member |
| `entity_create_spline` | live pass |  |
| `entity_create_table` | live pass |  |
| `entity_create_text` | live pass |  |
| `entity_create_wipeout` | unsupported | AutoCAD ActiveX has no wipeout constructor |
| `entity_delete` | live pass |  |
| `entity_delete_many` | live pass |  |
| `entity_edit_geometry` | live pass |  |
| `entity_edit_text` | live pass |  |
| `entity_get` | live pass |  |
| `entity_get_xdata` | live pass |  |
| `entity_list` | live pass |  |
| `entity_mirror` | live pass |  |
| `entity_modify_where` | live pass |  |
| `entity_move` | live pass |  |
| `entity_offset` | live pass |  |
| `entity_rotate` | live pass |  |
| `entity_scale` | live pass |  |
| `entity_select_smart` | live pass |  |
| `entity_set_properties` | live pass |  |
| `entity_set_xdata` | live pass |  |
| `hatch_add_boundary` | live pass |  |
| `hatch_edit` | live pass |  |
| `hatch_material` | live pass |  |
| `hatch_set_gradient` | live failure | AutoCAD reports "Problem in loading application" |
| `layer_create` | live pass |  |
| `layer_delete` | live pass |  |
| `layer_freeze` | live pass |  |
| `layer_hide` | live pass |  |
| `layer_isolate` | live pass |  |
| `layer_list` | live pass |  |
| `layer_lock` | live pass |  |
| `layer_merge` | live pass |  |
| `layer_modify` | live pass |  |
| `layer_rename` | live pass |  |
| `layer_set_current` | live pass |  |
| `layer_show` | live pass |  |
| `layer_state_delete` | live pass |  |
| `layer_state_list` | live pass |  |
| `layer_state_restore` | live pass |  |
| `layer_state_save` | live pass |  |
| `layer_thaw` | live pass |  |
| `layer_unlock` | live pass |  |
| `layout_copy` | live pass |  |
| `layout_create` | live pass |  |
| `layout_delete` | live pass |  |
| `layout_list` | live pass |  |
| `layout_rename` | live pass |  |
| `layout_set_current` | live pass |  |
| `leader_create_mleader` | live pass |  |
| `linetype_list` | live pass |  |
| `mleaderstyle_create` | live pass |  |
| `mleaderstyle_list` | live pass |  |
| `point_from_snap` | live pass |  |
| `point_intersection` | live pass |  |
| `point_tangent` | live pass |  |
| `selection_filter` | live pass |  |
| `selection_get` | live pass |  |
| `selection_polygon` | live pass |  |
| `selection_window` | live pass |  |
| `solid_boolean` | untested live | 3D is off (ENABLE_3D) |
| `solid_box` | untested live | 3D is off (ENABLE_3D) |
| `solid_cylinder` | untested live | 3D is off (ENABLE_3D) |
| `solid_extrude` | untested live | 3D is off (ENABLE_3D) |
| `solid_revolve` | untested live | 3D is off (ENABLE_3D) |
| `system_get_variable` | live pass |  |
| `text_find_replace` | live pass |  |
| `text_set_background` | live pass |  |
| `textstyle_create` | live pass |  |
| `textstyle_list` | live pass |  |
| `textstyle_set_current` | live pass |  |
| `ucs_list` | live pass |  |
| `view_named_list` | live pass |  |
| `view_named_restore` | live pass |  |
| `view_named_save` | live pass |  |
| `view_zoom_extents` | live pass |  |
| `view_zoom_window` | live pass |  |
| `viewport_create` | live pass |  |
| `viewport_delete` | live pass |  |
| `viewport_list` | live pass |  |
| `viewport_lock` | live pass |  |
| `viewport_set_scale` | live pass |  |

## Standard tier, composite tools

| Tool | Status | Note |
| --- | --- | --- |
| `arch_catalogue_insert` | live pass |  |
| `arch_catalogue_list` | live pass |  |
| `arch_dimension_chains` | live pass |  |
| `arch_grid` | live pass |  |
| `arch_opening` | live pass |  |
| `arch_plan_from_spec` | live pass |  |
| `arch_room` | live pass |  |
| `arch_rooms_detect` | live pass |  |
| `arch_schedule` | live pass |  |
| `arch_stair` | live pass |  |
| `arch_symbol` | live pass |  |
| `arch_wall` | live pass |  |
| `balloon_add` | live pass |  |
| `bom_extract` | live pass |  |
| `bom_table` | live pass |  |
| `boundary_trace` | unsupported | AutoCAD ActiveX has no BOUNDARY equivalent |
| `cad_batch` | live pass |  |
| `datum_feature` | live pass |  |
| `drawing_apply_iso_layers` | live pass |  |
| `drawing_apply_standard` | live pass |  |
| `drawing_critique` | live pass |  |
| `drawing_plan` | live pass |  |
| `drawing_preflight` | live pass |  |
| `drawing_purge` | live pass |  |
| `drawing_refine` | live pass |  |
| `drawing_scale_check` | live pass | accepts a DXF; a .dwg or .dwt path is refused |
| `drawing_settings` | live pass |  |
| `drawing_template_list` | live pass |  |
| `drawing_topology_check` | live pass |  |
| `drawing_understand` | live pass |  |
| `drawing_verify_requirements` | live pass |  |
| `gd_frame` | live pass |  |
| `gear_draw_helical_front_view` | live pass |  |
| `gear_draw_section_aa` | live pass |  |
| `gear_draw_spur_front_view` | live pass |  |
| `keyway_draw_keyed_bore` | live pass |  |
| `keyway_draw_section` | live pass |  |
| `linetype_load` | live pass |  |
| `mech_dimension_part` | live pass |  |
| `mech_hole_pattern` | live pass |  |
| `mech_part_draw` | live pass |  |
| `mech_part_from_spec` | live pass |  |
| `mech_part_inspect` | live pass |  |
| `mech_part_revise` | live pass |  |
| `mech_view_add` | live pass |  |
| `nest_parts` | live failure | upstream error: 'numpy.ndarray' object has no attribute 'magnitude' |
| `page_setup_apply` | live pass |  |
| `page_setup_list` | live pass |  |
| `pid_equipment_list` | live pass |  |
| `pid_from_spec` | live pass |  |
| `pid_graph` | live pass |  |
| `pid_instrument_index` | live pass |  |
| `pid_line_draw` | live pass |  |
| `pid_line_list` | live pass |  |
| `pid_symbol_insert` | live pass |  |
| `pid_symbol_list` | live pass |  |
| `pid_tag_parse` | live pass |  |
| `plot_style_list` | live pass |  |
| `revision_add` | live pass |  |
| `section_line` | live pass |  |
| `sheet_frame` | live pass |  |
| `std_feature_draw` | live pass |  |
| `std_part_insert` | live pass |  |
| `std_part_list` | live pass |  |
| `surface_texture` | live pass |  |
| `system_about` | live pass |  |
| `system_capabilities` | live pass |  |
| `system_preferences_get` | live pass |  |
| `system_set_variable` | live pass |  |
| `system_status` | live pass |  |
| `system_variable_describe` | live pass |  |
| `template_apply_layers` | live pass |  |
| `template_list` | live pass |  |
| `titleblock_apply` | live pass |  |
| `titleblock_apply_iso_a3` | live pass |  |
| `ucs_set` | live pass |  |
| `validation_check` | live pass |  |
| `view_screenshot` | live pass |  |
| `view_zoom_and_screenshot` | live pass |  |
| `weld_symbol` | live pass |  |

## Advanced tier

| Tool | Status | Note |
| --- | --- | --- |
| `batch_plot` | live pass |  |
| `cable_takeoff` | live pass |  |
| `data_extract` | live pass |  |
| `drawing_deliver` | live pass |  |
| `drawing_diff` | live pass |  |
| `drawing_export_dwg` | live pass |  |
| `drawing_export_dxf` | live pass |  |
| `drawing_export_pdf` | live pass |  |
| `drawing_finalize` | ran, drawing finding | ran; stopped on a missing HIDDEN linetype in the test drawing |
| `drawing_save_as` | live pass |  |
| `image_attach` | live pass |  |
| `pid_project` | live pass |  |
| `pipe_takeoff` | live pass |  |
| `xref_attach` | live pass |  |
| `xref_manage` | live pass |  |

## Refused in both tiers

| Tool | Status | Note |
| --- | --- | --- |
| `checkpoint_create` | refused | needs the durable journal; use live_checkpoint |
| `checkpoint_list` | refused | needs the durable journal; use live_checkpoint_list |
| `checkpoint_restore` | refused | opens a second document; use live_start(source='checkpoint:<job>/<n>') |
| `document_activate` | refused | document switching breaks the sole-document pin |
| `document_close` | refused | document switching breaks the sole-document pin; use live_finish |
| `drawing_audit` | refused | AUDIT goes through the command line; live_export audits in a Core Console |
| `drawing_close` | refused | document switching breaks the sole-document pin; use live_finish |
| `drawing_history` | refused | needs the durable journal (off in live-isolated mode) |
| `drawing_new` | refused | document switching breaks the sole-document pin; use a .dwt source |
| `drawing_open` | refused (verified) | document switching breaks the sole-document pin; use live_start(source=) |
| `drawing_redo` | refused | REDO goes through the command line |
| `drawing_template_save` | refused | SaveAs to a template re-points the document; use live_export |
| `drawing_undo` | refused | UNDO goes through the command line |
| `entity_chamfer` | refused | corner operations pick through the command line |
| `entity_extend` | refused | corner operations pick through the command line |
| `entity_fillet` | refused | corner operations pick through the command line |
| `entity_trim` | refused (verified) | corner operations pick through the command line |
| `system_launch` | refused (verified) | would launch or attach another AutoCAD |
| `system_preferences_set` | refused | changes the user's AutoCAD profile (global) |
| `system_prompt_message` | refused | interactive prompt needs window focus |
| `system_run_command` | refused (verified) | arbitrary command line; only the REGEN shim of the same name is offered |
| `system_run_lisp` | refused (verified) | arbitrary AutoLISP |
| `transaction_begin` | refused | UNDO marks go through the command line |
| `transaction_commit` | refused | UNDO marks go through the command line |
| `transaction_rollback` | refused | UNDO goes through the command line |
| `ucs_restore` | refused | WORLD restore goes through the command line |
| `user_pick_point` | refused | interactive input needs window focus |
| `user_select` | refused | interactive input needs window focus |
