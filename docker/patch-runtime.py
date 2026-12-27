"""Adapt the pinned legacy extensions during image assembly."""
from pathlib import Path
from sysconfig import get_path

packages = Path(get_path("purelib"))


def replace(path, old, new):
    path = packages / path
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f"Unexpected upstream source in {path}")
    path.write_text(source.replace(old, new))


for module in ("htmlgenerator", "stylechecker"):
    path = f"packtools/{module}.py"
    replace(path, "import pkg_resources", "from importlib.metadata import version")
    replace(path, "pkg_resources.get_distribution('packtools').version", "version('packtools')")

path = "packtools/catalogs/__init__.py"
replace(path, "from pkg_resources import iter_entry_points", "from importlib.metadata import entry_points")
replace(path, "iter_entry_points(group=self.group_name, name=None)", "entry_points(group=self.group_name)")

# Register Redis per application when Flask registers this blueprint.
path = "rq_scheduler_dashboard/web.py"
replace(path, "@blueprint.before_app_first_request\ndef setup_rq_connection():",
        "@blueprint.record_once\ndef setup_rq_connection(state):")
source = (packages / path).read_text()
start = source.index("def setup_rq_connection(state):")
end = source.index("@blueprint.before_request", start)
replace(path, source[start:end], source[start:end].replace("current_app.", "state.app."))
