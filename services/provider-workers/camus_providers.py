"""Private deployment entry point. The normal Camus API remains unchanged."""
from worker import enabled

if enabled("matrix"):
    import matrix_bridge
    matrix_bridge.install()

if enabled("graph") or enabled("light"):
    import graph_bridge
    graph_bridge.install()

from camus_tutor import app
