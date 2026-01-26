"""Hardware connection module for EYESY devices."""
from .base import ConnectionConfig, HardwareConnection
from .v2_connection import V2HardwareConnection
from .v3_connection import V3HardwareConnection

__all__ = [
    'ConnectionConfig',
    'HardwareConnection',
    'V2HardwareConnection',
    'V3HardwareConnection',
]
