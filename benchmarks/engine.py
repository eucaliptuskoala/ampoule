"""Run fresh sandbox sessions sequentially and verify every cleanup."""

from collections.abc import Callable
from datetime import datetime, timezone
from time import sleep, monotonic

from benchmarks import scenarios
from benchmarks.models import BenchmarkConfig, BenchmarkReport, TrialResult
from benchmarks.observer import DockerObserver
from sandbox.manager import SandboxManager
from sandbox.hardened_docker import HardenedDockerManager


class BenchmarkEngine:
    def __init__(
        self,
        manager: SandboxManager,
        observer: DockerObserver,
        interrupt_coordinator: Callable[[str], None] | None = None,
    ):
        self.manager = manager
        self.observer = observer
        self.interrupt_coordinator = interrupt_coordinator

    @staticmethod
    def build_trial_plan(config: BenchmarkConfig) -> list[str]:
        """Each entry creates one container. Crash trials always run separately."""
        plan = [config.scenario] * config.iterations
        plan.extend(['crash'] * config.crash_iterations)
        return plan

    def run(
        self,
        config: BenchmarkConfig,
        progress: Callable[[int, int, TrialResult], None] | None = None,
    ) -> BenchmarkReport:
        """Keep failed trials and continue only while removal is confirmed."""
        plan = self.build_trial_plan(config)
        if ('crash' in plan or 'recovery' in plan) and self.interrupt_coordinator is None:
            raise ValueError('Missing coordinator for crash scenario')

        report = BenchmarkReport(
            config=config,
            utc=datetime.now(timezone.utc).isoformat(),
            rows=[],
            environment=self.observer.environment_info(),
        )

        for index, scenario in enumerate(plan, start=1):
            trial_result = self.trial(scenario, config.workload)
            report.rows.append(trial_result)

            if progress:
                progress(index, len(plan), trial_result)

            # Avoid accumulating abandoned containers after a cleanup failure.
            if not trial_result.cleanup_verified:
                break

        return report

    def trial(self, scenario: str, workload: str = 'python') -> TrialResult:
        """Create and inspect one workspace, run checks and attempt cleanup even on failure."""
        trial_result = TrialResult(scenario)
        try:
            trial_result.session_id = scenarios.measure_duration(trial_result, 'start_ms', self.manager.create_session)
            trial_result.settings = self.observer.inspect(trial_result.session_id)
            self._run_scenario(trial_result, workload)
        except Exception as error:
            trial_result.errors.append(f'{type(error).__name__}: {error}')
        finally:
            if trial_result.session_id:
                try:
                    if scenario in ('all', 'build', 'containment'):
                        trial_result.resources = self.observer.resources(trial_result.session_id)
                except Exception as error:
                    trial_result.errors.append(f'Resource observation failed: {error}')
                finally:
                    self._cleanup(trial_result)

        return trial_result

    def _run_scenario(self, trial_result: TrialResult, workload: str) -> None:
        """Run checks sharing this workspace. 'all' groups the three regular checks."""
        scenario = trial_result.scenario
        if scenario == 'lifecycle':
            # Creation, inspection and cleanup are already handled by trial().
            return

        if scenario == 'deadline':
            scenarios.check_deadline(self.manager, trial_result)
            return

        if scenario == 'containment':
            scenarios.check_containment(self.manager, self.observer, trial_result)
            return

        if scenario == 'recovery':
            self._observe_recovery(trial_result)
            return

        if scenario == 'crash':
            self._observe_coordinator_failure(trial_result)
            return

        if scenario in ('all', 'build'):
            if workload == 'solen-java':
                scenarios.run_solen_build(self.manager, self.observer, trial_result)
            else:
                scenarios.run_python_build(self.manager, self.observer, trial_result)

        if scenario in ('all', 'isolation'):
            scenarios.inspect_process_isolation(self.manager, trial_result)

        if scenario in ('all', 'delay'):
            scenarios.run_delay_controls(self.manager, trial_result)

    def _observe_coordinator_failure(self, trial_result: TrialResult) -> None:
        """Check presence two seconds after coordinator loss, before fallback removal."""
        self.interrupt_coordinator(trial_result.session_id)
        sleep(2)
        trial_result.orphan_at_2s = self.observer.exists(trial_result.session_id)

    def _observe_recovery(self, trial: TrialResult) -> None:
        """Keep a live control session throughout the full 60-second observation window."""
        control = TrialResult('control')
        recovery = trial.recovery = {}
        try:
            control.session_id = self.manager.create_session()
            recovery['control_id'] = control.session_id
            self.interrupt_coordinator(trial.session_id)
            start = monotonic()
            sleep(2)
            trial.orphan_at_2s = self.observer.exists(trial.session_id)
            present = trial.orphan_at_2s
            while present and monotonic() - start < 60:
                sleep(max(0, min(1, start + 60 - monotonic())))
                present = self.observer.exists(trial.session_id)
            if not present:
                recovery['recovery_time_ms'] = round((monotonic() - start) * 1000, 3)
            sleep(max(0, start + 60 - monotonic()))
            present = self.observer.exists(trial.session_id)
            recovery['orphan_at_60s'] = present
            recovery['automatic_recovery'] = not present
            recovery['fallback_cleanup'] = present
            recovery['active_session_survived'] = self.manager.execute(control.session_id, 'pwd') == (0, '/app\n')
            if not recovery['active_session_survived']:
                trial.errors.append('Active control lost')
            if present and isinstance(self.manager, HardenedDockerManager):
                trial.errors.append('Recovery target missed')
        finally:
            if control.session_id:
                self._cleanup(control)
            recovery['control_removed'] = control.removed
            trial.errors.extend(control.errors)

    def _cleanup(self, trial_result: TrialResult) -> None:
        """Verify removal even if destroy failed. True means absent, False present, None unknown."""
        try:
            scenarios.measure_duration(trial_result, 'destroy_ms', self.manager.destroy, trial_result.session_id)
        except Exception as error:
            trial_result.errors.append(f'Destroy failed: {error}')

        try:
            trial_result.removed = not self.observer.exists(trial_result.session_id)
            if not trial_result.removed:
                trial_result.errors.append(f'Session still present: {trial_result.session_id}')
        except Exception as error:
            trial_result.errors.append(f'Cleanup unknown: {error}')
