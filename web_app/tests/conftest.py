import site
import sys
from pathlib import Path


project_deps = Path(__file__).resolve().parents[1] / ".pytest-deps"
if project_deps.exists():
    sys.path.insert(0, str(project_deps))

user_site = site.getusersitepackages()
if user_site and user_site not in sys.path:
    sys.path.append(user_site)
