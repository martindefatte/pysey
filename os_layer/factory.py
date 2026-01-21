"""Factory for creating OS instances."""
from typing import Dict, Type, List

from .base import EyesyOS
from .os_v2 import ETC
from .os_v3 import Eyesy
from .os_custom import CustomOS


# Registry of available OS versions
OS_REGISTRY: Dict[str, Type[EyesyOS]] = {
    "v2": ETC,
    "v2.1": ETC,
    "v3": Eyesy,
    "v3.1": Eyesy,
    "custom": CustomOS,
}

# Display names for UI
OS_NAMES: Dict[str, str] = {
    "v2": "ETC (v2.1)",
    "v3": "EYESY (v3.1)",
    "custom": "Custom OS",
}


def create_os(version: str = "v3") -> EyesyOS:
    """Create an OS instance by version string.

    Args:
        version: OS version ('v2', 'v2.1', 'v3', 'v3.1', 'custom')

    Returns:
        EyesyOS instance

    Raises:
        ValueError: If version is not recognized
    """
    version = version.lower()
    if version not in OS_REGISTRY:
        raise ValueError(f"Unknown OS version: {version}. Available: {list(OS_REGISTRY.keys())}")
    return OS_REGISTRY[version]()


def get_available_os_versions() -> List[str]:
    """Get list of available OS version keys."""
    return ["v2", "v3", "custom"]


def get_os_display_name(version: str) -> str:
    """Get display name for an OS version."""
    # Normalize version
    if version in ("v2", "v2.1"):
        return OS_NAMES["v2"]
    elif version in ("v3", "v3.1"):
        return OS_NAMES["v3"]
    elif version == "custom":
        return OS_NAMES["custom"]
    return version
