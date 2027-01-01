"""Allow ``python -m etl`` as a shortcut for ``python -m etl.run``."""

from etl.run import main

raise SystemExit(main())
