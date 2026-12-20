"""Fixed execution/evidence contracts; no discovery of executable manifests."""
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Callable

from dashboard.backend.results import linked, load_report, load_result_contract, project_report
from tools import run_approval_lab, run_containment_lab, run_context_lab, run_mcp_lab, run_retirement_lab, run_telemetry_lab
from tools.operation_events import SCENARIOS
from tools.validate_manifest import ROOT


@dataclass(frozen=True)
class Adapter:
    lab_id: str
    project_prefix: str
    scenarios: frozenset[str]
    requires_docker: bool
    timeout: int
    native_reader: Callable | None = None
    native_mode: str | None = None
    native_guided: bool | None = None

    def command(self, run_id, directory):
        if self.requires_docker:
            return [str(ROOT / "tools/run_lab01.py"), "--run-id", run_id, "--events"]
        return ["-m", "tools.run_dashboard_native", "--lab-id", self.lab_id,
                "--run-id", run_id, "--data-dir", str(Path(directory).absolute())]

    def evidence_path(self, run_id):
        root = "data/evidence" if self.requires_docker else f"data/{self.lab_id}/evidence"
        return f"{root}/{run_id}.json"

    def check_output(self, directory, run_id):
        if self.requires_docker:
            return
        root = Path(directory) / self.lab_id
        # Reject linked output directories or linked/pre-existing files for
        # this fresh run. Trusted local administrators still own filesystem access.
        for path in (Path(directory), root, root/"evidence", root/"observations"):
            if linked(path) or (path.exists() and not path.is_dir()):
                raise ValueError("Unsafe native output directory")
        for folder in ("evidence", "observations"):
            path = root / folder / (run_id + ".json")
            if linked(path) or path.exists():
                raise ValueError("Native output already exists")

    def read(self, directory, run_id):
        if self.requires_docker:
            return load_report(directory, run_id)
        report, _ = self.read_native_pair(directory, run_id, dashboard_owned=True)
        # Verify the dashboard projection before accepting a native run.
        self.project(report)
        return report

    def read_native_pair(self, directory, run_id, *, dashboard_owned=False):
        """Validate a saved native pair; dashboard-owned runs additionally bind execution mode."""
        root = Path(directory) / self.lab_id
        for path in (Path(directory), root, root/"evidence", root/"observations",
                     root/"evidence"/(run_id+".json"), root/"observations"/(run_id+".json")):
            if linked(path):
                raise ValueError("Linked native evidence rejected")
        if self.native_reader is None:
            raise ValueError("No native evidence reader")
        try:
            report, observations = self.native_reader(run_id, output=root)
        except (IndexError, AttributeError) as exc:
            raise ValueError("Invalid native evidence shape") from exc
        if dashboard_owned and self.native_mode is not None and observations.get("mode") != self.native_mode:
            raise ValueError("Native evidence execution mode mismatch")
        if dashboard_owned and self.native_guided is not None and observations.get("guided") is not self.native_guided:
            raise ValueError("Native evidence guided flag mismatch")
        if (report["run_id"], report["lab_id"], report["project"]) != (
                run_id, self.lab_id, self.project_prefix + run_id):
            raise ValueError("Native evidence identity mismatch")
        return report, observations

    def project(self, report):
        return project_report(report, load_result_contract(self.lab_id))


ADAPTERS = MappingProxyType({
    "lab-01": Adapter("lab-01", "eas-a04-", frozenset(SCENARIOS), True, 1000),
    "lab-05": Adapter("lab-05", "ar-mcp-local-",
                      frozenset(c.scenario for c in run_mcp_lab.CASES), False, 120,
                      run_mcp_lab.read_saved_run),
    "lab-06": Adapter("lab-06", "ar-approval-local-",
                      frozenset(c.id for c in run_approval_lab.CASES), False, 120,
                      run_approval_lab.read_saved_run, "scripted_reviewer"),
    "lab-07": Adapter("lab-07", "ar-context-local-",
                      frozenset(c.id for c in run_context_lab.CASES), False, 120,
                      run_context_lab.read_saved_run, "automated"),
    "lab-08": Adapter("lab-08", "ar-telemetry-local-",
                      frozenset(c.id for c in run_telemetry_lab.CASES), False, 120,
                      run_telemetry_lab.read_saved_run, "native", False),
    "lab-09": Adapter("lab-09", "ar-containment-local-",
                      frozenset(c.id for c in run_containment_lab.CASES), False, 120,
                      run_containment_lab.read_saved_run, native_guided=False),
    "lab-10": Adapter("lab-10", "ar-retirement-local-",
                      frozenset(c.id for c in run_retirement_lab.CASES), False, 120,
                      run_retirement_lab.read_saved_run, native_guided=False),
})
