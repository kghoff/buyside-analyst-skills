"""The scripts folder on the path (pytest.ini's pythonpath does it for pytest; this keeps a direct run working too)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
