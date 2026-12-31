"""Compatibility entry point for Cycle 2 commands."""
import sys
from benchmarks.coordinator import IMAGE, interrupt_coordinator, run_child_coordinator

__all__ = ['IMAGE', 'interrupt_coordinator', 'run_child_coordinator']

if __name__ == '__main__':
    if sys.argv[1:2] == ['--coordinator']:
        run_child_coordinator(*sys.argv[2:])
    else:
        from benchmarks.cli import main
        sys.exit(main(['run', *sys.argv[1:]]))
