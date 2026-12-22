"""Point every work folder at a private temp folder before the package is imported."""

import os
import shutil
import tempfile

_HOME = tempfile.mkdtemp(prefix="draftdock-mcp-test-")
os.environ["DRAFTDOCK_HOME"] = _HOME
os.environ["AUTOCAD_MCP_BACKEND"] = "ezdxf"  # a test must never reach a real AutoCAD
os.environ["CAD_LAUNCH"] = "never"
os.environ["ACCORECONSOLE_PATH"] = "off"
os.environ["ACADMCP_STATE_DIR"] = os.path.join(_HOME, "state")

from draftdock_mcp.paths import ensure_folders  # noqa: E402

ensure_folders()


def _block_real_com():
    """No test may reach an AutoCAD that is open on this PC.

    Some upstream tests fake the document but still ask COM for the running
    application, which would attach to the developer's own session. Every way to get
    one is replaced for the whole run; a test that needs an application patches in a fake.
    """
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return

    def blocked(*args, **kwargs):
        raise pythoncom.com_error(-2147221021, "COM connections are blocked in tests", None, None)

    for module, names in (
        (win32com.client, ("GetActiveObject", "GetObject", "Dispatch", "DispatchEx")),
        (pythoncom, ("GetActiveObject", "CoCreateInstance", "CoCreateInstanceEx")),
    ):
        for name in names:
            setattr(module, name, blocked)


_block_real_com()


def pytest_sessionfinish():
    shutil.rmtree(_HOME, ignore_errors=True)
