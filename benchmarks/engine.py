from datetime import datetime, timezone
from time import sleep

from benchmarks import scenarios
from benchmarks.models import BenchmarkConfig, BenchmarkReport, TrialResult
from sandbox.manager import SandboxManager


class BenchmarkEngine:
    def __init__(self, manager: SandboxManager, observer, interrupt_coordinator=None):
        self.manager = manager
        self.observer = observer
        self.interrupt_coordinator = interrupt_coordinator

    def trial(self, scenario, workload='python'):
        row = TrialResult(scenario)
        try:
            row.session_id = scenarios.timed(row, 'start_ms', self.manager.create_session)
            row.settings = self.observer.inspect(row.session_id)
            if scenario in ('all', 'build'):
                build = scenarios.solen_build if workload == 'solen-java' else scenarios.build
                build(self.manager, self.observer, row)
            if scenario in ('all', 'isolation'):
                scenarios.isolation(self.manager, row)
            if scenario in ('all', 'delay'):
                scenarios.delay(self.manager, row)
            if scenario == 'crash':
                self.interrupt_coordinator(row.session_id)
                sleep(2)
                row.orphan_at_2s = self.observer.exists(row.session_id)
        except Exception as error:
            row.errors.append(f'{type(error).__name__}: {error}')
        finally:
            if row.session_id:
                self._cleanup(row)
        return row

    def _cleanup(self, row):
        try:
            scenarios.timed(row, 'destroy_ms', self.manager.destroy, row.session_id)
        except Exception as error:
            row.errors.append(f'Destroy failed: {error}')
        try:
            row.removed = not self.observer.exists(row.session_id)
            if not row.removed:
                row.errors.append(f'Session still present: {row.session_id}')
        except Exception as error:
            row.errors.append(f'Cleanup unknown: {error}')

    def run(self, config: BenchmarkConfig, progress=None):
        plan = [] if config.scenario == 'crash' else [config.scenario] * config.iterations
        if config.scenario in ('all', 'crash') and config.crash_iterations:
            if self.interrupt_coordinator is None:
                raise ValueError('Missing coordinator for crash scenario')
            plan.extend(['crash'] * config.crash_iterations)

        report = BenchmarkReport(config, datetime.now(timezone.utc).isoformat(), [], self.observer.environment_info())
        for index, scenario in enumerate(plan, 1):
            row = self.trial(scenario, config.workload)
            report.rows.append(row)
            if progress:
                progress(index, len(plan), row)
            if row.removed is not True:
                break  # Never accumulate sessions when cleanup cannot be verified.
        return report
