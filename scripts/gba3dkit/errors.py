"""Project-specific exceptions."""


class Gba3dKitError(Exception):
    """Base exception for predictable user-facing failures."""


class BoundsError(Gba3dKitError):
    """Raised when a decoder would read outside its input."""


class FormatError(Gba3dKitError):
    """Raised when bytes do not follow the expected format."""


class ProfileError(Gba3dKitError):
    """Raised when a declarative extraction profile is invalid."""


class UnsupportedFormatError(Gba3dKitError):
    """Raised when a recognized format is not implemented."""
