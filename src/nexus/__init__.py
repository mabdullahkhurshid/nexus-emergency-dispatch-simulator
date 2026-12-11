"""NEXUS - Intelligent Emergency Response and Crisis Simulation System.

Package layout (dependencies only point downwards):

* ``ui``          - PySide6 command centre (event-driven layer)
* ``simulation``  - discrete-event engine, scenarios, city generator
* ``dispatch``    - allocation strategies, cost functions, explanations
* ``algorithms``  - hand-written priority queue, routing, assignment, search
* ``domain``      - entities, enums and the road network
* ``persistence`` - SQLite run history and exports
* ``analytics``   - metrics and benchmarks
"""

__version__ = "0.1.0"
APP_NAME = "NEXUS"
