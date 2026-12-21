#!/usr/bin/env python3
import os
import sys
from pathlib import Path

runtime = Path(os.environ.get('PQAGENT_ROOT') or '/opt/pqagent') / 'runtime'
if not (runtime / 'container_inventory.py').is_file():
    raise SystemExit(
        f'PQAgent runtime is unavailable at {runtime}. '
        'Install the PQAgent container toolchain there or set PQAGENT_ROOT to its root directory.'
    )
sys.path.insert(0, str(runtime))
from container_inventory import main
raise SystemExit(main())
