# Vendored upstream code

This folder is a copy of [U-C4N/Autocad-MCP](https://github.com/U-C4N/Autocad-MCP) at tag
`v1.8.1`, MIT licensed, Copyright (c) 2026 Umutcan Edizsalan. The licence is in `LICENSE`
beside this file. Only the modules the live server needs at runtime are included.

Changes made here:

- `backends/com_backend.py`
  - `leader_create_mleader`: `AddMLeader` returns a tuple under late binding; element 0 is used.
  - `analysis_entities_in_region`: `SelectCrossing` is not a selection-set member; replaced
    by a bounding-box overlap over the target space.
  - `analysis_select_by_layer`: `SelectAll` is not a selection-set member; replaced by
    `Select` with the "all" mode.
- `engineering/arch/materials.py`, `engineering/mech/standards/materials.py`: hatch-pattern
  notes reworded. No pattern, angle or scale changed.
- `version.py`: fixed string instead of a package-metadata lookup.
- `templates/`: the binary `.dwt` files are left out; the `.dxf` files are unchanged.
- This README replaces nothing upstream; `templates/README.md` was shortened.
