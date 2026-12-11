"""Use this folder's configuration even when started from another environment."""
from pathlib import Path
import runpy
import sys
from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
load_dotenv(root / '.env', override=True)
sys.path.insert(0, str(root))
sys.argv = [str(root / 'run.py')]
runpy.run_path(str(root / 'run.py'), run_name='__main__')
