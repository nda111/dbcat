"""The wheel carries dbcat's build (apps/web/dist, made first: `npm run build -w @dbcat/web`) as dbcat_server/web/: a server with
its own site on serves dbcat's pages from it (corecat's site.py, App(web=...)). An editable install (development, the tests) doesn't
copy it: plugin.py finds apps/web/dist beside it then."""
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class WebBuild(BuildHookInterface):
    PLUGIN_NAME = 'dbcat-web'

    def initialize(self, version, build_data):
        if self.target_name != 'wheel' or version == 'editable':
            return
        dist = Path(self.root).parent / 'web' / 'dist'
        if not (dist / 'index.html').is_file():
            raise RuntimeError(f'dbcat is not built ({dist}): run `npm run build -w @dbcat/web` first, then build the wheel '
                               'from the folder (uv build --wheel apps/plugin)')
        build_data['force_include'][str(dist)] = 'dbcat_server/web'
