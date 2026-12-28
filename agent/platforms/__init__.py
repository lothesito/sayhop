"""The only door to the operating system. `here` is the platform of this computer; nothing outside this package asks which one it is."""

import sys

if sys.platform == "darwin":
    from .mac import MacPlatform as _Platform
elif sys.platform.startswith("linux"):
    from .linux import LinuxPlatform as _Platform
else:
    raise ImportError(f"Sayhop does not run on {sys.platform}")

here = _Platform()
