"""Repository policy checks for F05 workflow; no claim of hosted execution."""
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = yaml.load((ROOT / ".github/workflows/validation.yml").read_text(encoding="utf-8"),
                                 Loader=yaml.BaseLoader)

    def test_read_only_unprivileged_events_and_host_matrix(self):
        flow = self.workflow
        self.assertEqual(flow["permissions"], {"contents": "read"})
        self.assertEqual(set(flow["on"]), {"push", "pull_request", "workflow_dispatch"})
        jobs = flow["jobs"]
        self.assertEqual(set(jobs), {"baseline", "dependency-audit", "control-api"})
        baseline = jobs["baseline"]
        self.assertEqual(baseline["strategy"]["fail-fast"], "false")
        rows = baseline["strategy"]["matrix"]["include"]
        self.assertEqual({(row["os"], row["shell"], row["label"]) for row in rows}, {
            ("ubuntu-24.04", "bash", "bash"), ("windows-2025", "pwsh", "powershell-7"),
            ("windows-2025", "powershell", "powershell-5.1"),
        })
        self.assertEqual(len({row["id"] for row in rows}), 4)
        self.assertEqual({(row["id"], row["python"]) for row in rows}, {
            ("linux-bash", "3.13"), ("linux-bash-python314", "3.14"),
            ("windows-powershell-7", "3.13"), ("windows-powershell-5.1", "3.13"),
        })
        setup = next(step for step in baseline["steps"] if step.get("uses", "").startswith("actions/setup-python@"))
        self.assertEqual(setup["with"]["python-version"], "${{ matrix.python }}")
        for job in jobs.values():
            self.assertNotIn("services", job)
            self.assertNotIn("permissions", job)
            self.assertNotIn("container", job)
            self.assertNotIn("continue-on-error", job)
            for step in job["steps"]:
                self.assertNotIn("continue-on-error", step)
                self.assertNotIn("env", step)
                if "shell" in step:
                    self.assertIn(step["shell"], {"bash", "pwsh", "powershell"})
                if "uses" in step:
                    self.assertRegex(step["uses"], r"^actions/(checkout|setup-python|setup-node|upload-artifact)@[a-f0-9]{40}$")
                if step.get("uses", "").startswith("actions/checkout@"):
                    self.assertEqual(step["with"]["persist-credentials"], "false")

    def test_macos_advisory_is_manual_independent_and_honest(self):
        mac = yaml.load((ROOT / ".github/workflows/macos-advisory.yml").read_text(encoding="utf-8"),
                        Loader=yaml.BaseLoader)
        self.assertEqual(set(mac["on"]), {"workflow_dispatch"})
        self.assertEqual(mac["permissions"], {"contents": "read"})
        self.assertNotEqual(mac["concurrency"]["group"], self.workflow["concurrency"]["group"])
        self.assertEqual(set(mac["jobs"]), {"baseline"})
        job = mac["jobs"]["baseline"]
        self.assertEqual(job["runs-on"], "macos-15")
        self.assertNotIn("continue-on-error", job)
        self.assertNotIn("needs", job)
        steps = job["steps"]
        for step in steps:
            self.assertNotIn("continue-on-error", step)
            if "uses" in step:
                self.assertRegex(step["uses"], r"^actions/(checkout|setup-python|setup-node|upload-artifact)@[a-f0-9]{40}$")
        commands = "\n".join(step.get("run", "") for step in steps)
        self.assertIn("pip install -r dashboard/backend/requirements-lock.txt", commands)
        self.assertIn("npm ci --no-audit --no-fund", commands)
        self.assertIn("tools.validate_workspace --shell bash --report data/validation/ci-report.json", commands)
        self.assertIn("steps.validate_bash.outcome == 'failure'", steps[-1]["if"])
        self.assertEqual(steps[-1]["with"]["if-no-files-found"], "error")
        self.assertTrue(all("needs" not in job for job in self.workflow["jobs"].values()))

    def test_literal_shell_steps_cover_each_matrix_lane(self):
        # GitHub's first hosted run rejected matrix expressions in steps.shell.
        baseline = self.workflow["jobs"]["baseline"]
        steps = baseline["steps"]
        for row in baseline["strategy"]["matrix"]["include"]:
            shell, label = row["shell"], row["label"]
            selected = [step for step in steps if step.get("if") == f"matrix.shell == '{shell}'"]
            self.assertEqual(len(selected), 2)
            install, validate = selected
            for step in selected:
                self.assertEqual(step["shell"], shell)
            self.assertIn("python -m venv .venv", install["run"])
            self.assertIn("pip install -r dashboard/backend/requirements-lock.txt", install["run"])
            self.assertIn("ci --no-audit --no-fund", install["run"])
            if shell != "bash":
                self.assertIn("$PSVersionTable.PSVersion", install["run"])
                self.assertEqual(install["run"].count("if ($LASTEXITCODE -ne 0)"), 3)
            self.assertIn(f"-m tools.validate_workspace --shell {label}", validate["run"])
            upload = next(step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@"))
            for outcome in ("success", "failure"):
                self.assertIn(f"steps.{validate['id']}.outcome == '{outcome}'", upload["if"])

    def test_separate_control_api_install_and_runtime_check(self):
        steps = self.workflow["jobs"]["control-api"]["steps"]
        commands = "\n".join(step.get("run", "") for step in steps)
        self.assertIn("-r services/control-api/requirements-lock.txt -r services/control-api/requirements.txt", commands)
        self.assertIn("data/validation/service-venv/bin/python -m pip check", commands)
        self.assertIn("-m unittest discover -s services/control-api", commands)
        self.assertNotIn("dashboard/backend", commands)

    def test_preferred_runtime_for_service_audit_and_manual_docker(self):
        for job_name in ("control-api", "dependency-audit"):
            steps = self.workflow["jobs"][job_name]["steps"]
            setup = next(step for step in steps if step.get("uses", "").startswith("actions/setup-python@"))
            self.assertEqual(setup["with"]["python-version"], "3.14")
        manual = yaml.load((ROOT / ".github/workflows/lab01-docker-validation.yml").read_text(encoding="utf-8"),
                           Loader=yaml.BaseLoader)
        self.assertEqual(set(manual["on"]), {"workflow_dispatch"})
        setup = next(step for step in manual["jobs"]["lab01"]["steps"] if step.get("uses", "").startswith("actions/setup-python@"))
        self.assertEqual(setup["with"]["python-version"], "3.14")

    def test_python_docker_bases_are_preferred_runtime_and_digest_pinned(self):
        bases = []
        for path in ("services/control-api/Dockerfile", "infrastructure/spire/Dockerfile",
                     "infrastructure/free-lab/experiment/Dockerfile"):
            matches = [line for line in (ROOT / path).read_text(encoding="utf-8").splitlines()
                       if line.startswith("FROM python:")]
            self.assertEqual(len(matches), 1)
            self.assertRegex(matches[0], r"^FROM python:3\.14-slim-bookworm@sha256:[0-9a-f]{64}$")
            bases.extend(matches)
        self.assertEqual(len(set(bases)), 1)

    def test_shared_runner_and_exact_report_artifacts(self):
        jobs = self.workflow["jobs"]
        for name, command, path in (
            ("baseline", "tools.validate_workspace", "data/validation/ci-report.json"),
            ("dependency-audit", "tools.audit_dependencies", "data/validation/dependency-audit.json"),
        ):
            steps = jobs[name]["steps"]
            commands = "\n".join(step.get("run", "") for step in steps)
            self.assertIn(f"-m {command}", commands)
            self.assertIn(f"--report {path}", commands)
            self.assertNotRegex(commands, r"EAS_RUN_.*=1|docker compose|pip-audit --fix|npm audit fix")
            uploads = [step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@")]
            self.assertEqual(len(uploads), 1)
            upload = uploads[0]
            self.assertIn("always()", upload["if"])
            self.assertEqual(upload["with"]["path"], path)
            self.assertEqual(upload["with"]["if-no-files-found"], "error")
            self.assertEqual(upload["with"]["retention-days"], "14")


if __name__ == "__main__":
    unittest.main()
