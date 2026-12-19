import sys

if len(sys.argv) > 1 and sys.argv[1] == "web":
    # `python -m claudex web` starts the web edition, which runs on this same
    # engine. Imported only here so the CLI never pays for the web package.
    from claudex_web.__main__ import main as web_main

    sys.exit(web_main(sys.argv[2:]))

from .cli import main

sys.exit(main())
