"""Dynamic mode loading for EYESY emulator.

Modes are Python files with setup() and draw() functions that render
visuals using pygame, controlled by the EYESY OS object.
"""
import importlib.util
import os
import re
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, List, Any


def convert_python2_to_3(source: str) -> str:
    """Convert Python 2 print statements to Python 3.

    The official EYESY v2 modes (EYESY_Modes_Pygame) use Python 2 syntax.
    This function converts common patterns so they run on Python 3.

    Args:
        source: Python 2 source code

    Returns:
        Python 3 compatible source code
    """
    # Pattern to match Python 2 print statements
    # Handles: print 'string', print x, print x + y, print x, y
    # But avoids matching print() which is already Python 3
    lines = source.split('\n')
    converted_lines = []

    for line in lines:
        # Check for Python 2 print statement (not already a function call)
        # Match 'print' followed by space and something that's not '('
        match = re.match(r'^(\s*)print\s+(?!\()(.+)$', line)
        if match:
            indent = match.group(1)
            args = match.group(2).rstrip()
            # Convert to print() function call
            converted_lines.append(f'{indent}print({args})')
        else:
            converted_lines.append(line)

    return '\n'.join(converted_lines)


class GfxdrawWrapper:
    """Wrapper for pygame.gfxdraw that auto-converts float coordinates to int.

    Python 2 modes use division that returns integers (5/2 = 2), but Python 3
    division returns floats (5/2 = 2.5). pygame.gfxdraw functions require
    integer coordinates, so this wrapper converts them automatically.
    """

    def __init__(self, real_gfxdraw):
        self._real_gfxdraw = real_gfxdraw

    def __getattr__(self, name):
        """Wrap any gfxdraw function to convert float args to int."""
        func = getattr(self._real_gfxdraw, name)
        if not callable(func):
            return func

        def wrapper(*args, **kwargs):
            # Convert float arguments to int (except for color tuples and surfaces)
            converted_args = []
            for i, arg in enumerate(args):
                if isinstance(arg, float):
                    converted_args.append(int(arg))
                elif isinstance(arg, (list, tuple)) and i > 0:
                    # Could be coordinates or color - convert floats in sequences
                    # but preserve the sequence type
                    converted = []
                    for item in arg:
                        if isinstance(item, float):
                            converted.append(int(item))
                        else:
                            converted.append(item)
                    converted_args.append(type(arg)(converted))
                else:
                    converted_args.append(arg)
            return func(*converted_args, **kwargs)

        return wrapper


class PygameWrapper:
    """Wrapper for pygame module that provides Python 2 compatible gfxdraw.

    Injects a wrapped gfxdraw that auto-converts float coordinates to int.
    All other pygame attributes pass through unchanged.
    """

    def __init__(self, real_pygame):
        self._real_pygame = real_pygame
        self._gfxdraw_wrapper = None

    @property
    def gfxdraw(self):
        """Return wrapped gfxdraw module."""
        if self._gfxdraw_wrapper is None:
            import pygame.gfxdraw as real_gfxdraw
            self._gfxdraw_wrapper = GfxdrawWrapper(real_gfxdraw)
        return self._gfxdraw_wrapper

    def __getattr__(self, name):
        """Pass through all other pygame attributes."""
        return getattr(self._real_pygame, name)


# Global wrapped pygame instance (created once, shared by all modes)
_wrapped_pygame = None
_gfxdraw_patched = False


def get_wrapped_pygame():
    """Get or create the wrapped pygame module."""
    global _wrapped_pygame
    if _wrapped_pygame is None:
        import pygame
        _wrapped_pygame = PygameWrapper(pygame)
    return _wrapped_pygame


def patch_pygame_gfxdraw():
    """Patch pygame.gfxdraw functions to auto-convert float coordinates to int.

    This patches the real pygame.gfxdraw module in sys.modules so that all code
    using 'import pygame' gets the patched version. This is necessary because
    Python's import system bypasses our namespace injection.

    Call this once at startup before loading any modes.
    """
    global _gfxdraw_patched
    if _gfxdraw_patched:
        return

    import pygame.gfxdraw as gfxdraw

    # List of gfxdraw functions that take coordinate arguments
    funcs_to_patch = [
        'pixel', 'hline', 'vline', 'line', 'rectangle', 'box',
        'circle', 'aacircle', 'filled_circle',
        'ellipse', 'aaellipse', 'filled_ellipse',
        'arc', 'pie', 'trigon', 'aatrigon', 'filled_trigon',
        'polygon', 'aapolygon', 'filled_polygon',
        'textured_polygon', 'bezier'
    ]

    def make_wrapper(original_func):
        """Create a wrapper that converts float args to int."""
        def wrapper(*args, **kwargs):
            converted_args = []
            for i, arg in enumerate(args):
                if isinstance(arg, float):
                    converted_args.append(int(arg))
                elif isinstance(arg, (list, tuple)) and i > 0:
                    # Convert floats in sequences (coordinates)
                    converted = []
                    for item in arg:
                        if isinstance(item, float):
                            converted.append(int(item))
                        else:
                            converted.append(item)
                    converted_args.append(type(arg)(converted))
                else:
                    converted_args.append(arg)
            return original_func(*converted_args, **kwargs)
        return wrapper

    # Patch each function
    for func_name in funcs_to_patch:
        if hasattr(gfxdraw, func_name):
            original = getattr(gfxdraw, func_name)
            setattr(gfxdraw, func_name, make_wrapper(original))

    _gfxdraw_patched = True
    print("Patched pygame.gfxdraw for Python 2 float compatibility")


_random_patched = False
_pygame_draw_patched = False


def patch_pygame_draw():
    """Patch pygame.draw functions to auto-convert float width/radius to int.

    Python 2's / operator returns int, Python 3's returns float. Many stock EYESY
    modes calculate line widths like `etc.knob3 * 10` and pass floats to pygame.draw.
    pygame.draw functions require int for width parameters.

    Call this once at startup before loading any modes.
    """
    global _pygame_draw_patched
    if _pygame_draw_patched:
        return

    import pygame.draw as draw

    # Functions that take width as the last positional arg
    funcs_with_width = ['line', 'lines', 'aaline', 'aalines', 'rect', 'polygon',
                        'circle', 'ellipse', 'arc']

    def make_draw_wrapper(original_func, func_name):
        """Create a wrapper that converts width/radius args to int."""
        def wrapper(*args, **kwargs):
            # Convert width kwarg if present
            if 'width' in kwargs:
                kwargs['width'] = int(kwargs['width'])
            if 'radius' in kwargs:
                kwargs['radius'] = int(kwargs['radius'])

            # Convert the last positional arg (usually width) for functions that use it
            # We need to be careful here - not all calls include width
            new_args = list(args)
            for i, arg in enumerate(new_args):
                if isinstance(arg, float):
                    new_args[i] = int(arg)
            return original_func(*new_args, **kwargs)
        return wrapper

    for func_name in funcs_with_width:
        if hasattr(draw, func_name):
            original = getattr(draw, func_name)
            setattr(draw, func_name, make_draw_wrapper(original, func_name))

    _pygame_draw_patched = True
    print("Patched pygame.draw for Python 2 float compatibility")


def patch_random_module():
    """Patch random.randrange and random.randint to auto-convert float args to int.

    Python 2's / operator returns int, Python 3's returns float. Many stock EYESY
    modes do calculations like `100*xres/1280` and pass the result to range() or
    random.randrange(), which require int args.

    Call this once at startup before loading any modes.
    """
    global _random_patched
    if _random_patched:
        return

    import random

    _original_randrange = random.randrange
    _original_randint = random.randint

    def _patched_randrange(*args):
        """randrange wrapper that converts float args to int."""
        return _original_randrange(*[int(a) for a in args])

    def _patched_randint(a, b):
        """randint wrapper that converts float args to int."""
        return _original_randint(int(a), int(b))

    random.randrange = _patched_randrange
    random.randint = _patched_randint

    _random_patched = True
    print("Patched random module for Python 2 float compatibility")


# Track if imp module has been patched
_imp_patched = False


def patch_imp_module():
    """Inject a fake 'imp' module into sys.modules for Python 3.12+ compatibility.

    The 'imp' module was deprecated in Python 3.4 and removed in Python 3.12.
    Some EYESY modes (like Flash Cards) use imp.load_source() to dynamically
    load Python files.

    Call this once at startup before loading any modes.
    """
    global _imp_patched
    if _imp_patched:
        return

    import types

    # Create fake imp module
    imp_module = types.ModuleType('imp')

    def load_source(name, path):
        """Load a Python source file as a module (imp.load_source compatibility)."""
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None:
            raise ImportError(f"Cannot load module from {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    imp_module.load_source = load_source

    # Inject into sys.modules so 'import imp' works
    sys.modules['imp'] = imp_module

    _imp_patched = True
    print("Patched imp module for Python 3.12+ compatibility")


@dataclass
class Mode:
    """Represents a loaded EYESY mode."""
    name: str
    path: Path
    setup: Optional[Callable] = None
    draw: Optional[Callable] = None
    module: Any = None
    error: Optional[str] = None

    @property
    def is_valid(self) -> bool:
        """Mode is valid if it has at least a draw function."""
        return self.draw is not None and self.error is None


class ModeLoader:
    """Handles dynamic loading and management of EYESY modes."""

    def __init__(self, modes_path: str = "modes", os_version: str = "v3"):
        self.modes_base_path = Path(modes_path)
        self._os_version = os_version
        self._modes: List[Mode] = []
        self._current_index: int = 0
        self._current_mode: Optional[Mode] = None

    @property
    def modes_path(self) -> Path:
        """Get the current modes path for compatibility."""
        return self.modes_base_path

    @property
    def os_version(self) -> str:
        """Current OS version."""
        return self._os_version

    @os_version.setter
    def os_version(self, value: str) -> None:
        """Set OS version and clear mode cache."""
        if value != self._os_version:
            self._os_version = value
            self._modes = []
            self._current_mode = None
            self._current_index = 0

    def _get_os_folder(self) -> str:
        """Get the OS-specific folder name."""
        return "V2" if self._os_version == "v2" else "V3"

    def _scan_directory(self, path: Path) -> List[Mode]:
        """Scan a directory for modes.

        Args:
            path: Directory to scan

        Returns:
            List of discovered modes
        """
        modes = []

        if not path.exists():
            return modes

        # Look for mode folders (directories containing main.py)
        for item in sorted(path.iterdir()):
            if item.is_dir():
                main_py = item / "main.py"
                if main_py.exists():
                    mode = Mode(
                        name=item.name,
                        path=main_py,
                    )
                    modes.append(mode)

        # Also check for standalone .py files (for testing)
        for item in sorted(path.glob("*.py")):
            if item.is_file() and item.name != "__init__.py":
                mode = Mode(
                    name=item.stem,
                    path=item,
                )
                modes.append(mode)

        return modes

    def scan_modes(self) -> List[Mode]:
        """Scan the modes directories and find all valid mode folders.

        Scans both the OS-specific folder (V2 or V3) and the Custom folder.
        EYESY modes are folders containing a main.py file with draw() function.

        If a mode with the same name exists in both locations, Custom takes
        priority (user modes override built-in modes).

        Returns:
            List of discovered modes (not yet loaded)
        """
        os_folder = self._get_os_folder()

        # Scan OS-specific folder (V2 or V3)
        os_path = self.modes_base_path / os_folder
        os_modes = self._scan_directory(os_path)

        # Scan Custom folder for this OS version
        custom_path = self.modes_base_path / "Custom" / os_folder
        custom_modes = self._scan_directory(custom_path)

        # Deduplicate: Custom modes take priority over built-in modes
        # Use a dict to track modes by name (case-insensitive)
        modes_by_name = {}

        # Add built-in modes first
        for mode in os_modes:
            modes_by_name[mode.name.lower()] = mode

        # Custom modes override built-in modes with same name
        for mode in custom_modes:
            modes_by_name[mode.name.lower()] = mode

        # Convert back to list and sort
        self._modes = list(modes_by_name.values())
        self._modes.sort(key=lambda m: m.name.lower())

        # Count unique modes
        unique_count = len(self._modes)
        total_scanned = len(os_modes) + len(custom_modes)
        duplicates = total_scanned - unique_count

        print(f"Found {unique_count} modes for OS {os_folder}")
        print(f"  - {len(os_modes)} from {os_path}")
        print(f"  - {len(custom_modes)} from {custom_path}")
        if duplicates > 0:
            print(f"  - {duplicates} duplicates removed (Custom overrides built-in)")

        return self._modes

    def load_mode(self, mode: Mode) -> Mode:
        """Load a mode's Python module.

        Args:
            mode: Mode object with path set

        Returns:
            Mode object with setup/draw functions populated (or error set)
        """
        try:
            # Add mode's parent directory to path for relative imports
            mode_dir = str(mode.path.parent)
            if mode_dir not in sys.path:
                sys.path.insert(0, mode_dir)

            # Create unique module name to avoid conflicts
            module_name = f"eyesy_mode_{mode.name}_{id(mode)}"

            # Read source and convert Python 2 to Python 3
            with open(mode.path, 'r', encoding='utf-8') as f:
                source = f.read()

            # Convert Python 2 print statements to Python 3
            source = convert_python2_to_3(source)

            # Compile the converted source
            code = compile(source, str(mode.path), 'exec')

            # Create module and execute
            import types
            module = types.ModuleType(module_name)
            module.__file__ = str(mode.path)
            module.__loader__ = None
            sys.modules[module_name] = module

            # Inject Python 2 compatibility builtins
            # These are common Python 2 functions that don't exist in Python 3
            module.__dict__['unichr'] = chr        # Python 2's unichr is Python 3's chr
            module.__dict__['unicode'] = str       # Python 2's unicode is Python 3's str
            module.__dict__['long'] = int          # Python 2's long is Python 3's int
            module.__dict__['raw_input'] = input   # Python 2's raw_input is Python 3's input

            # Python 2's / operator returns int, Python 3's returns float
            # range() and random.randrange() require int args, so wrap them
            def _py2_range(*args):
                """range() wrapper that converts float args to int (Python 2 compat)."""
                return range(*[int(a) for a in args])

            module.__dict__['range'] = _py2_range
            module.__dict__['xrange'] = _py2_range  # Python 2's xrange

            # Wrap random module to handle float args in randrange/randint
            import random as _real_random

            class _Py2RandomWrapper:
                """Wrapper for random module that converts float args to int."""
                def __getattr__(self, name):
                    return getattr(_real_random, name)

                def randrange(self, *args):
                    return _real_random.randrange(*[int(a) for a in args])

                def randint(self, a, b):
                    return _real_random.randint(int(a), int(b))

            module.__dict__['random'] = _Py2RandomWrapper()

            # Inject wrapped pygame with Python 2 compatible gfxdraw
            # This auto-converts float coordinates to int (Python 2 division returned int)
            module.__dict__['pygame'] = get_wrapped_pygame()

            # Execute the compiled code in the module's namespace
            exec(code, module.__dict__)

            mode.module = module

            # Extract setup and draw functions
            if hasattr(module, 'setup'):
                mode.setup = module.setup
            if hasattr(module, 'draw'):
                mode.draw = module.draw
            else:
                mode.error = "Mode missing required draw() function"

        except Exception as e:
            mode.error = f"Error loading mode: {e}\n{traceback.format_exc()}"

        return mode

    def reload_mode(self, mode: Mode) -> Mode:
        """Reload a mode from disk.

        Args:
            mode: Mode to reload

        Returns:
            Reloaded mode
        """
        # Clear previous state
        mode.setup = None
        mode.draw = None
        mode.module = None
        mode.error = None

        return self.load_mode(mode)

    def get_mode_by_index(self, index: int) -> Optional[Mode]:
        """Get mode by index."""
        if 0 <= index < len(self._modes):
            return self._modes[index]
        return None

    def get_mode_by_name(self, name: str) -> Optional[Mode]:
        """Get mode by name."""
        for mode in self._modes:
            if mode.name == name:
                return mode
        return None

    @property
    def modes(self) -> List[Mode]:
        """All discovered modes."""
        return self._modes

    @property
    def mode_count(self) -> int:
        """Number of discovered modes."""
        return len(self._modes)

    @property
    def current_index(self) -> int:
        """Current mode index."""
        return self._current_index

    @current_index.setter
    def current_index(self, value: int) -> None:
        """Set current mode index (wraps around)."""
        if self._modes:
            self._current_index = value % len(self._modes)

    @property
    def current_mode(self) -> Optional[Mode]:
        """Currently selected mode."""
        return self._current_mode

    def select_mode(self, index: int) -> Optional[Mode]:
        """Select and load a mode by index.

        Args:
            index: Mode index

        Returns:
            Loaded mode or None if index invalid
        """
        mode = self.get_mode_by_index(index)
        if mode is None:
            return None

        self._current_index = index

        # Load if not already loaded
        if mode.draw is None and mode.error is None:
            self.load_mode(mode)

        self._current_mode = mode
        return mode

    def select_mode_by_name(self, name: str) -> Optional[Mode]:
        """Select and load a mode by name."""
        for i, mode in enumerate(self._modes):
            if mode.name == name:
                return self.select_mode(i)
        return None

    def next_mode(self) -> Optional[Mode]:
        """Select next mode (wraps around)."""
        if not self._modes:
            return None
        return self.select_mode((self._current_index + 1) % len(self._modes))

    def previous_mode(self) -> Optional[Mode]:
        """Select previous mode (wraps around)."""
        if not self._modes:
            return None
        return self.select_mode((self._current_index - 1) % len(self._modes))

    def reload_current(self) -> Optional[Mode]:
        """Reload the current mode from disk."""
        if self._current_mode:
            self.reload_mode(self._current_mode)
            return self._current_mode
        return None

    def preload_all_modes(self, screen=None, os_obj=None) -> None:
        """Pre-load all modes into sys.modules for meta-mode support.

        Meta-modes like Randomizer access other modes via sys.modules[folder_name].
        This loads all modes upfront, calls their setup() to initialize variables,
        and registers them by their folder names.

        Also wraps draw() functions to handle both calling conventions:
        - v2 style: draw(screen, etc)
        - v3 style: draw(eyesy)

        Args:
            screen: Pygame surface for modes that need it during setup
            os_obj: OS object (ETC/Eyesy) to pass to setup()
        """
        import inspect

        def needs_screen_arg(func):
            """Check if function expects screen as first argument."""
            try:
                sig = inspect.signature(func)
                params = list(sig.parameters.keys())
                return len(params) >= 2 or (params and params[0] == 'screen')
            except (ValueError, TypeError):
                return False

        def make_adaptive_draw(original_draw):
            """Wrap draw function to accept both (screen, etc) and (eyesy) calls."""
            if needs_screen_arg(original_draw):
                # Already v2 style, return as-is
                return original_draw
            else:
                # v3 style - wrap to accept (screen, etc) but only pass etc
                def adaptive_draw(screen, etc):
                    # v3-style modes expect eyesy.screen to be set
                    etc.screen = screen
                    return original_draw(etc)
                return adaptive_draw

        print(f"Pre-loading all {len(self._modes)} modes for meta-mode support...")

        # Save original OS state if we have an OS object
        original_mode_root = None
        original_auto_clear = None
        if os_obj:
            if hasattr(os_obj, 'mode_root'):
                original_mode_root = os_obj.mode_root
            if hasattr(os_obj, 'auto_clear'):
                original_auto_clear = os_obj.auto_clear

        setup_count = 0
        for mode in self._modes:
            # Load if not already loaded
            if mode.draw is None and mode.error is None:
                self.load_mode(mode)

            # Register by folder name in sys.modules (for meta-mode access)
            if mode.module is not None:
                # Wrap the draw function to handle both calling conventions
                if hasattr(mode.module, 'draw') and mode.module.draw is not None:
                    mode.module.draw = make_adaptive_draw(mode.module.draw)
                sys.modules[mode.name] = mode.module

                # Call setup() to initialize mode variables (required for Randomizer)
                if screen is not None and os_obj is not None and mode.setup is not None:
                    try:
                        # Set mode_root to this mode's actual path
                        mode_path = str(mode.path.parent)
                        os_obj.mode_root = mode_path

                        # Call setup to initialize mode globals
                        if needs_screen_arg(mode.setup):
                            mode.setup(screen, os_obj)
                        else:
                            mode.setup(os_obj)
                        setup_count += 1
                    except Exception as e:
                        print(f"  Setup warning for {mode.name}: {e}")

        # Restore original OS state
        if os_obj:
            if original_mode_root is not None:
                os_obj.mode_root = original_mode_root
            if original_auto_clear is not None:
                os_obj.auto_clear = original_auto_clear

        loaded_count = sum(1 for m in self._modes if m.module is not None)
        print(f"  Pre-loaded {loaded_count} modes, called setup() on {setup_count}")

    def get_mode_names(self) -> List[str]:
        """Get list of all mode folder names (for etc.mode_names)."""
        return [mode.name for mode in self._modes]

    def get_modes_path(self) -> str:
        """Get base path to modes directory with trailing slash."""
        os_folder = self._get_os_folder()
        path = str(self.modes_base_path / os_folder)
        if not path.endswith('/'):
            path += '/'
        return path

    def get_mode_path(self, mode_name: str) -> str:
        """Get the actual path for a mode by name.

        This handles modes that may be in different directories
        (V2/ vs Custom/V2/).

        Args:
            mode_name: The mode folder name

        Returns:
            Full path to mode directory, or empty string if not found
        """
        for mode in self._modes:
            if mode.name == mode_name:
                return str(mode.path.parent)
        return ""
