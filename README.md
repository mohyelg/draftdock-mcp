# DraftDock MCP

**Isolated agent windows for AutoCAD® software (unofficial)**

> **Beta (0.1.0).** Tested on one PC with AutoCAD 2027. Tools and settings may still change.
> Work on copies and check the results.

> **Installing with an AI assistant?** Paste this repository's link into it and say
> "install this for me". It should follow **[INSTALL_FOR_AI.md](INSTALL_FOR_AI.md)**.

An MCP server for Windows that gives an AI agent its own visible AutoCAD® window. Up to two
agent windows can run at once. Each works on a private copy of a drawing you chose, and
**your own AutoCAD windows and your original files are never touched**.

*Unofficial community project. Not affiliated with, authorized, sponsored or endorsed by
Autodesk, Inc. Autodesk, AutoCAD and DWG are trademarks of Autodesk, Inc. A licensed copy of
AutoCAD is required and not included. See [NOTICES.md](NOTICES.md).*

## How it works

1. You copy a drawing into the **inbox** folder.
2. The agent calls `live_start`. A new AutoCAD window opens on a private copy.
3. You watch it draw. It can save checkpoints along the way.
4. The agent calls `live_finish`. AutoCAD closes and the result appears in the **outbox**.

## Requirements

- Windows 10 or 11, 64-bit
- **AutoCAD 2027** (version 26.x), licensed and started by hand at least once. AutoCAD LT
  and other releases are not supported.
- Python 3.11 or newer, or [uv](https://docs.astral.sh/uv/), which provides Python itself
- Git, for installing from GitHub

## Quick install

```powershell
uv tool install git+https://github.com/mohyelg/draftdock-mcp
draftdock-mcp --doctor
```

`--doctor` checks the PC without starting AutoCAD. When it says `READY`, add the server to
your client. For Claude Code:

```powershell
claude mcp add --scope user draftdock -- draftdock-mcp --agent claude-code
```

[INSTALL_FOR_AI.md](INSTALL_FOR_AI.md) has the settings for Claude Desktop, Codex, Cursor and
VS Code. These also work:

```powershell
uvx --from git+https://github.com/mohyelg/draftdock-mcp draftdock-mcp --doctor
pip install git+https://github.com/mohyelg/draftdock-mcp
```

## Folders and settings

Everything is under `%LOCALAPPDATA%\draftdock-mcp`:

| Folder | Contents |
|---|---|
| `inbox` | Drawings you share: `.dwg` or `.dwt` in the AutoCAD 2018 format |
| `outbox` | The finished drawing of each session |
| `jobs` | One folder per session: working copy, `checkpoints`, `exports`. Never deleted automatically |

| Option or variable | Meaning |
|---|---|
| `--advanced` or `DRAFTDOCK_ADVANCED=1` | Advanced tier |
| `--agent NAME` | Label shown for this client's window |
| `--dashboard` | List running sessions |
| `DRAFTDOCK_HOME` | Use another work folder (absolute path) |
| `DRAFTDOCK_ACAD_DIR` | AutoCAD folder, if it is not found automatically |

## Tools

### Standard tier: 223 tools

Session tools: `live_sources`, `live_start`, `live_status`, `live_checkpoint`,
`live_checkpoint_list`, `live_reconnect`, `live_finish`, and a `system_run_command` that
accepts only `REGEN`.

<details><summary><b>3D solids (off, untested)</b> (5)</summary>

`solid_boolean`, `solid_box`, `solid_cylinder`, `solid_extrude`, `solid_revolve`

</details>

<details><summary><b>Architecture</b> (12)</summary>

`arch_catalogue_insert`, `arch_catalogue_list`, `arch_dimension_chains`, `arch_grid`, `arch_opening`, `arch_plan_from_spec`, `arch_room`, `arch_rooms_detect`, `arch_schedule`, `arch_stair`, `arch_symbol`, `arch_wall`

</details>

<details><summary><b>Blocks</b> (8)</summary>

`block_create_from_entities`, `block_define`, `block_explode`, `block_find_references`, `block_get_attributes`, `block_insert`, `block_list`, `block_set_attributes`

</details>

<details><summary><b>Dimensions and styles</b> (15)</summary>

`dimension_aligned`, `dimension_angular`, `dimension_auto`, `dimension_diameter`, `dimension_linear`, `dimension_radius`, `dimstyle_create`, `dimstyle_list`, `dimstyle_modify`, `dimstyle_set_current`, `mleaderstyle_create`, `mleaderstyle_list`, `textstyle_create`, `textstyle_list`, `textstyle_set_current`

</details>

<details><summary><b>Draw and edit</b> (49)</summary>

`boundary_from_entities`, `boundary_trace`, `cad_batch`, `construction_clear`, `construction_xline`, `entity_array_polar`, `entity_array_rectangular`, `entity_batch_create`, `entity_batch_modify`, `entity_change_space`, `entity_copy`, `entity_create_arc`, `entity_create_block_ref`, `entity_create_circle`, `entity_create_ellipse`, `entity_create_hatch`, `entity_create_line`, `entity_create_mtext`, `entity_create_point`, `entity_create_polyline`, `entity_create_rectangle`, `entity_create_revcloud`, `entity_create_spline`, `entity_create_table`, `entity_create_text`, `entity_create_wipeout`, `entity_delete`, `entity_delete_many`, `entity_edit_geometry`, `entity_edit_text`, `entity_get`, `entity_get_xdata`, `entity_list`, `entity_mirror`, `entity_modify_where`, `entity_move`, `entity_offset`, `entity_rotate`, `entity_scale`, `entity_select_smart`, `entity_set_properties`, `entity_set_xdata`, `hatch_add_boundary`, `hatch_edit`, `hatch_material`, `hatch_set_gradient`, `leader_create_mleader`, `text_find_replace`, `text_set_background`

</details>

<details><summary><b>Drawing, checks and settings</b> (26)</summary>

`document_list`, `drawing_apply_iso_layers`, `drawing_apply_standard`, `drawing_critique`, `drawing_info`, `drawing_plan`, `drawing_preflight`, `drawing_properties_get`, `drawing_properties_set`, `drawing_purge`, `drawing_refine`, `drawing_save`, `drawing_scale_check`, `drawing_settings`, `drawing_template_list`, `drawing_topology_check`, `drawing_understand`, `drawing_verify_requirements`, `system_about`, `system_capabilities`, `system_get_variable`, `system_preferences_get`, `system_set_variable`, `system_status`, `system_variable_describe`, `validation_check`

</details>

<details><summary><b>Layers and linetypes</b> (22)</summary>

`layer_create`, `layer_delete`, `layer_freeze`, `layer_hide`, `layer_isolate`, `layer_list`, `layer_lock`, `layer_merge`, `layer_modify`, `layer_rename`, `layer_set_current`, `layer_show`, `layer_state_delete`, `layer_state_list`, `layer_state_restore`, `layer_state_save`, `layer_thaw`, `layer_unlock`, `linetype_list`, `linetype_load`, `template_apply_layers`, `template_list`

</details>

<details><summary><b>Layouts, views, plotting setup</b> (23)</summary>

`layout_copy`, `layout_create`, `layout_delete`, `layout_list`, `layout_rename`, `layout_set_current`, `page_setup_apply`, `page_setup_list`, `plot_style_list`, `ucs_list`, `ucs_set`, `view_named_list`, `view_named_restore`, `view_named_save`, `view_screenshot`, `view_zoom_and_screenshot`, `view_zoom_extents`, `view_zoom_window`, `viewport_create`, `viewport_delete`, `viewport_list`, `viewport_lock`, `viewport_set_scale`

</details>

<details><summary><b>Measure and analyse</b> (17)</summary>

`analysis_bounding_box`, `analysis_entity_stats`, `analysis_find_in_region`, `analysis_layer_stats`, `analysis_list_properties`, `analysis_measure_area`, `analysis_measure_distance`, `analysis_measure_entity`, `analysis_select_by_layer`, `analysis_select_by_type`, `point_from_snap`, `point_intersection`, `point_tangent`, `selection_filter`, `selection_get`, `selection_polygon`, `selection_window`

</details>

<details><summary><b>Mechanical</b> (22)</summary>

`centre_marks`, `datum_feature`, `gd_frame`, `gear_draw_helical_front_view`, `gear_draw_section_aa`, `gear_draw_spur_front_view`, `keyway_draw_keyed_bore`, `keyway_draw_section`, `mech_dimension_part`, `mech_hole_pattern`, `mech_part_draw`, `mech_part_from_spec`, `mech_part_inspect`, `mech_part_revise`, `mech_view_add`, `nest_parts`, `section_line`, `std_feature_draw`, `std_part_insert`, `std_part_list`, `surface_texture`, `weld_symbol`

</details>

<details><summary><b>P&ID</b> (9)</summary>

`pid_equipment_list`, `pid_from_spec`, `pid_graph`, `pid_instrument_index`, `pid_line_draw`, `pid_line_list`, `pid_symbol_insert`, `pid_symbol_list`, `pid_tag_parse`

</details>

<details><summary><b>Sheets and lists</b> (7)</summary>

`balloon_add`, `bom_extract`, `bom_table`, `revision_add`, `sheet_frame`, `titleblock_apply`, `titleblock_apply_iso_a3`

</details>

### Advanced tier: 17 more, with `--advanced`

`live_export`, `live_stage_reference`, `batch_plot`, `cable_takeoff`, `data_extract`, `drawing_deliver`, `drawing_diff`, `drawing_export_dwg`, `drawing_export_dxf`, `drawing_export_pdf`, `drawing_finalize`, `drawing_save_as`, `image_attach`, `pid_project`, `pipe_takeoff`, `xref_attach`, `xref_manage`

### Refused in both tiers

`checkpoint_create`, `checkpoint_list`, `checkpoint_restore`, `document_activate`, `document_close`, `drawing_audit`, `drawing_close`, `drawing_history`, `drawing_new`, `drawing_open`, `drawing_redo`, `drawing_template_save`, `drawing_undo`, `entity_chamfer`, `entity_extend`, `entity_fillet`, `entity_trim`, `system_launch`, `system_preferences_set`, `system_prompt_message`, `system_run_command`, `system_run_lisp`, `transaction_begin`, `transaction_commit`, `transaction_rollback`, `ucs_restore`, `user_pick_point`, `user_select`

The result for each tool is in [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md).

## Safety model

- The server starts its own AutoCAD process and never attaches to a running one.
- Around every tool call it checks the process, window, version, document and path. If
  anything does not match, the session is closed to further calls.
- File access is limited to the session's job folder.
- There is no arbitrary command line and no AutoLISP, in either tier.
- Advanced mode lets content in from other inbox files and writes results out as files.

It is not a sandbox: share only drawings you trust. What the agent reads from a drawing goes
to your AI provider. See [SECURITY.md](SECURITY.md) and [docs/DESIGN.md](docs/DESIGN.md).

## Known limits

- **No undo or atomic rollback.** `transaction_*`, undo and redo are refused. A checkpoint is
  taken before each changing `cad_batch`; restore one as a new session with
  `live_start("checkpoint:<job>/<n>")`.
- **Refused:** trim, extend, fillet, chamfer, audit, opening a second drawing, and anything
  that needs mouse input.
- **Unsupported:** revision clouds, wipeouts, boundary tracing and changing an object's space.
- **Failed in live tests:** `hatch_set_gradient` and `nest_parts`.
- **3D solids are switched off and untested.**
- **No reconnect after Save As.** With some clients AutoCAD also closes when the client does.
- `dimension_auto` on a very large selection can take more than five minutes.
- AutoCAD may briefly take the keyboard focus when it starts.
- **Results may be saved in the AutoCAD 2010 DWG format,** because AutoCAD uses its default save
  format in safe mode. To put a result back in the inbox, first save it in the 2018 format.
- The per-tool results come from the development build. The packaged version passed one live
  run: two overlapping sessions with drawing, batch, checkpoint, export and finish.

## Troubleshooting

| Problem | What to do |
|---|---|
| The client shows no tools | Run `draftdock-mcp --doctor`. Use the full path of the command in the config, then restart the client completely |
| `AutoCAD 2027 was not found` | Set `DRAFTDOCK_ACAD_DIR` to the folder that contains `acad.exe` |
| `live_start` times out | The first start is slow. Start AutoCAD by hand once, close its dialogs, and raise the client's tool timeout to 300 seconds |
| `Expected a trusted AC1032 drawing or template` | Save the file in the AutoCAD 2018 DWG format |
| `Source has an AutoCAD lock` or `Source busy` | The inbox file is open somewhere. Close it |
| `Both live slots are busy` | Finish a session. `draftdock-mcp --dashboard` lists them |
| `Binding lost` | The window or drawing was changed or closed by hand. The working copy is in `jobs`; start a new session |
| The inbox looks empty to the agent | Some packaged apps redirect `%LOCALAPPDATA%`. Set `DRAFTDOCK_HOME` to a folder such as `C:\DraftDock` in the client's `env` |

## Uninstall

1. Remove the `draftdock` entry from your client (`claude mcp remove --scope user
   draftdock` in Claude Code) and restart the client.
2. Run `uv tool uninstall draftdock-mcp`, or `pip uninstall draftdock-mcp`.
3. Save anything you need from `%LOCALAPPDATA%\draftdock-mcp`, then delete that folder.

## Development

```powershell
python -m venv .venv
.venv\Scripts\pip install -e ".[test]"
.venv\Scripts\python -m pytest
```

The tests do not need AutoCAD and never connect to one.

## Credits

DraftDock MCP is a derivative of [U-C4N/Autocad-MCP](https://github.com/U-C4N/Autocad-MCP) by
Umutcan Edizsalan (MIT). The drawing tools come from that project; DraftDock adds the isolated
windows, their safety checks and the packaging. It was developed under the working name
"AutoCAD Live". The upstream author does not maintain or endorse this project.

## License

[MIT](LICENSE). Third-party notices are in [NOTICES.md](NOTICES.md).
