"""dbcat's plugin for the CSW Studio server.

dbcat is the files app: a person's own files on their server, and every app's (bibcat's PDFs, pdfcat's), as one tree. It keeps no data
of its own: everything is the server's storage (corecat 1.6, corecat/storage), which it reaches whole for the account signed in
(`drive=True`): /api/dbcat/store/... Another app reaches only its own space, what it made, and what's handed to it.

It carries dbcat's pages too (web/, put in the wheel by hatch_build.py), for a server's own site (corecat's site.py)."""
from importlib.metadata import PackageNotFoundError, version as _dist_version
from pathlib import Path

from corecat import App


def _version():
    try:
        return _dist_version('dbcat-server')
    except PackageNotFoundError:  # (not installed: run from the folder)
        return '0.0.0'


def _web():
    """dbcat's build: in the wheel, dbcat_server/web; installed editable (development, the tests), apps/web/dist beside it, once
    built; else none (dbcat can't be opened at the server's own site, only at dbcat.ghyeok.com)"""
    here = Path(__file__).resolve().parent
    for at in (here / 'web', here.parents[1] / 'web' / 'dist'):
        if (at / 'index.html').is_file():
            return at
    return None


app = App(name='dbcat', version=_version(), drive=True, corecat='>=1.6.0.dev0,<2', web=_web(), repo='nda111/dbcat')
