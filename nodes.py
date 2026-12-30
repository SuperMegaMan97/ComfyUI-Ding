import logging
import math
import os
import subprocess
import sys
import threading
from functools import wraps
from pathlib import Path

NODE_NAME = "ComfyUI-Ding"
LOGGER = logging.getLogger(NODE_NAME)
SOUNDS_DIR = Path(__file__).resolve().parent / "Sounds"
SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".ogg"}
NO_SOUNDS = "(No sounds found)"
DEFAULT_SUCCESS = "Ding.mp3"
DEFAULT_FAILURE = "Fail.mp3"
DEFAULT_VOLUME = 0.75


class AnyType(str):
    """Wildcard socket type compatible with ComfyUI's type comparison."""

    def __ne__(self, other: object) -> bool:
        return False


ANY = AnyType("*")


def _sound_path(name: str) -> Path:
    """Only allow audio files directly inside Sounds, including resolved links."""
    file = Path(name)
    invalid = f"Invalid or missing sound: {name!r}"
    if file.name != name or file.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(invalid)

    path = (SOUNDS_DIR / file).resolve()
    if (
        path.parent != SOUNDS_DIR.resolve()
        or path.suffix.lower() not in SUPPORTED_EXTENSIONS
        or not path.is_file()
    ):
        raise ValueError(invalid)
    return path


def _list_sound_files() -> list[str]:
    sounds = []
    try:
        SOUNDS_DIR.mkdir(exist_ok=True)
        for file in SOUNDS_DIR.iterdir():
            try:
                _sound_path(file.name)
                sounds.append(file.name)
            except (ValueError, OSError, RuntimeError):
                continue
    except OSError as exc:
        LOGGER.warning("Unable to read the Sounds folder: %s", exc)
    return sorted(sounds)


def _players(filename: str, volume: float):
    yield ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error",
           "-volume", str(round(volume * 100)), filename]
    if sys.platform == "darwin":
        yield ["afplay", "-v", str(volume), filename]
    elif sys.platform == "linux":
        yield ["paplay", f"--volume={round(volume * 65536)}", filename]
        yield ["aplay", filename]


def _play_sound(sound: str, volume: float) -> None:
    try:
        path = _sound_path(sound)
        filename = str(path)
        errors = []
        for command in _players(filename, volume):
            try:
                subprocess.run(command, check=True, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            except (OSError, subprocess.CalledProcessError) as exc:
                errors.append(f"{command[0]}: {exc}")

        if sys.platform != "win32":
            raise RuntimeError("; ".join(errors))
        if path.suffix.lower() == ".wav":
            import winsound

            winsound.PlaySound(filename, winsound.SND_FILENAME)
        else:
            os.startfile(filename)
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        LOGGER.warning("Unable to play %r: %s", sound, exc)


def _volume(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _schedule_sound(sound: str, volume: float) -> None:
    if volume <= 0.0 or sound == NO_SOUNDS:
        return

    try:
        threading.Thread(
            target=_play_sound,
            args=(sound, volume),
            name=NODE_NAME,
            daemon=True,
        ).start()
    except RuntimeError as exc:
        LOGGER.warning("Unable to start audio playback: %s", exc)


def _notify_workflow_failure(prompt: dict) -> None:
    """Read failure settings from the failed prompt, not a previously run node."""
    notified = set()

    for node in prompt.values():
        if node.get("class_type") != NODE_NAME:
            continue

        inputs = node.get("inputs", {})
        sound = inputs.get("Failure", DEFAULT_FAILURE)
        volume = inputs.get("Volume", DEFAULT_VOLUME)

        # Linked widget values may be unavailable when an upstream node fails.
        if (
            not isinstance(sound, str)
            or not isinstance(volume, (int, float))
            or not math.isfinite(volume)
        ):
            LOGGER.warning("Failure and Volume must be direct widget values for failure alerts.")
            continue

        settings = (sound, _volume(volume))
        if settings not in notified:
            notified.add(settings)
            _schedule_sound(*settings)


def install_failure_hook() -> None:
    """Attach once to ComfyUI's workflow-level execution error handler."""
    try:
        from execution import PromptExecutor
        from comfy.model_management import InterruptProcessingException

        original = PromptExecutor.handle_execution_error
    except (ImportError, AttributeError) as exc:
        LOGGER.warning("Workflow failure notifications unavailable: %s", exc)
        return

    if getattr(original, "_comfyui_ding_hook", False):
        return

    @wraps(original)
    def handle_execution_error(self, *args, **kwargs):
        # Both older and newer executors supply the original prompt as the
        # second argument and the exception as the sixth argument.
        try:
            return original(self, *args, **kwargs)
        finally:
            try:
                prompt = kwargs.get("prompt", args[1] if len(args) > 1 else None)
                error = kwargs.get("ex", args[5] if len(args) > 5 else None)

                if isinstance(prompt, dict) and not isinstance(
                    error, InterruptProcessingException
                ):
                    _notify_workflow_failure(prompt)
            except Exception:
                # A notification must never interfere with ComfyUI error handling.
                LOGGER.exception("Unable to dispatch the workflow failure notification.")

    handle_execution_error._comfyui_ding_hook = True
    PromptExecutor.handle_execution_error = handle_execution_error


class ComfyUIDing:
    """Play a notification without modifying the input or blocking execution."""

    @classmethod
    def INPUT_TYPES(cls):
        choices = _list_sound_files() or [NO_SOUNDS]

        def sound_menu(default, tooltip):
            return choices, {
                "default": default if default in choices else choices[0],
                "tooltip": tooltip,
                "alt_text": tooltip,
            }

        return {
            "required": {
                "*": (ANY, {"tooltip": "Any input passed through unchanged."}),
                "Success": sound_menu(DEFAULT_SUCCESS, "Accepts WAV, MP3, and OGG."),
                "Failure": sound_menu(DEFAULT_FAILURE, "Plays if any node causes the workflow to fail."),
                "Volume": ("FLOAT", {
                    "default": DEFAULT_VOLUME,
                    "min": 0.0,
                    "max": 1.0,
                    "step": 0.01,
                    "display": "slider",
                    "tooltip": "Playback volume (0.0 = muted, 1.0 = 100%).",
                }),
            }
        }

    RETURN_TYPES = (ANY,)
    RETURN_NAMES = ("*",)
    FUNCTION = "notify"
    CATEGORY = "utils/audio"
    OUTPUT_NODE = True

    def notify(self, Success: str, Failure: str, Volume: float = DEFAULT_VOLUME, **kwargs):
        _schedule_sound(Success, _volume(Volume))
        return (kwargs["*"],)


NODE_CLASS_MAPPINGS = {NODE_NAME: ComfyUIDing}
NODE_DISPLAY_NAME_MAPPINGS = {NODE_NAME: NODE_NAME}
