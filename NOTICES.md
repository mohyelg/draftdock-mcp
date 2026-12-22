# Notices

## Upstream project

This project is a derivative (fork) of **Autocad-MCP** by Umutcan Edizsalan,
<https://github.com/U-C4N/Autocad-MCP>, version 1.8.1, MIT License. The upstream code is in
`src/draftdock_mcp/_upstream/` with its original licence, and the changes made to it are
listed in that folder's `README.md`. Tests in `tests/upstream/` also come from that project.
The upstream author does not maintain, endorse or support this derivative.

New code in this repository is also under the MIT License (see `LICENSE`).

## Trademarks

This is an independent, community-made project. It is not affiliated with, authorized,
sponsored or endorsed by Autodesk, Inc. Autodesk, AutoCAD and DWG are registered trademarks
or trademarks of Autodesk, Inc., and/or its subsidiaries and/or affiliates in the USA and/or
other countries. All other brand names, product names or trademarks belong to their
respective holders. The names are used only to say what this software works with.

A separately licensed, installed copy of AutoCAD is required. No Autodesk software,
documentation, template, pattern file or library is included here.

## Third-party packages

Installed by the package manager, not redistributed in this repository.

| Package | Licence |
|---|---|
| pywin32 | PSF-2.0 |
| psutil | BSD-3-Clause |
| mcp (Python SDK) | MIT |
| fastmcp | Apache-2.0 |
| ezdxf | MIT |
| pydantic | MIT |
| pypdf | BSD-3-Clause |
| Pillow | MIT-CMU |
| matplotlib | PSF-based (matplotlib licence) |
| openpyxl | MIT |

Their own dependencies are permissively licensed too, except `certifi`, which is MPL-2.0
(file-level copyleft, used unmodified).
