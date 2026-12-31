"""Assemble local runtimes independently of the CLI."""
import platform
from contextlib import contextmanager, nullcontext

import docker

from benchmarks.coordinator import interrupt_coordinator
from benchmarks.engine import BenchmarkEngine
from benchmarks.observer import DockerObserver
from benchmarks.reports import revision, save
from sandbox.docker_manager import DockerManager
from sandbox.hardened_docker import HardenedDockerManager
from sandbox.policy import HardeningPolicy
from sandbox.reaper import independent_reaper


class BenchmarkService:
    @contextmanager
    def prepare(self, config):
        """Keep one pinned image, manager, observer and optional reaper for the run."""
        hardened = config.runtime == 'hardened'
        with independent_reaper() if hardened else nullcontext() as directory:
            if hardened:
                policy = HardeningPolicy(**(config.policy or {}))
                manager = HardenedDockerManager(config.image, policy, directory)
            else:
                manager = DockerManager(config.image)
            try:
                if not manager.is_available():
                    raise RuntimeError(f'Docker unavailable: {manager.init_error}')
                image = manager.client.images.get(config.image)
                manager.image = image.id

                def interrupt(session_id: str):
                    if hardened:
                        manager.release(session_id)
                    interrupt_coordinator(image.id, session_id, directory=directory)

                observer = DockerObserver(manager.client)
                metadata = dict(image_id=image.id, digests=image.attrs.get('RepoDigests') or [],
                                git=revision(), python=platform.python_version(), docker_sdk=docker.__version__)
                yield BenchmarkEngine(manager, observer, interrupt), metadata
            finally:
                manager.close()

    def run(self, config, output, progress=None):
        """Save the effective policy alongside observations even when a trial fails."""
        with self.prepare(config) as (engine, metadata):
            report = engine.run(config, progress)
            report.environment.update(metadata)
        return save(report, output)
