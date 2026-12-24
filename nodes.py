import logging
import math
import os
import platform
import subprocess
import threading
from functools import wraps
from pathlib import Path

LOGGER = logging.getLogger("ComfyUI-Ding")
SOUNDS_DIR = Path(__file__).resolve().parent / "Sounds"
SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".ogg"}
NO_SOUNDS = "(No sounds found)"
DEFAULT_SUCCESS = "Wow.wav"
DEFAULT_FAILURE = "Fail.wav"
DEFAULT_VOLUME = 0.75


class AnyType(str):
    """Wildcard socket type compatible with ComfyUI's type comparison."""

    def __ne__(self, other: object) -> bool:
        return False


ANY = AnyType("*")


def _sound_path(name: str) -> Path:
    """Resolve only supported audio files directly inside Sounds."""
    path = (SOUNDS_DIR / name).resolve()
    if (
        path.parent != SOUNDS_DIR.resolve()
        or Path(name).name != name
        or Path(name).suffix.lower() not in SUPPORTED_EXTENSIONS
        or path.suffix.lower() not in SUPPORTED_EXTENSIONS
        or not path.is_file()
    ):
        raise ValueError(f"Invalid or missing sound: {name!r}")
    return path


def _list_sound_files() -> list[str]:
    try:
        SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
        sounds = []
        for path in SOUNDS_DIR.iterdir():
            try:
                _sound_path(path.name)
            except (ValueError, OSError, RuntimeError):
                continue
            sounds.append(path.name)
        return sorted(sounds)
    except OSError as exc:
        LOGGER.warning("Unable to read the Sounds folder: %s", exc)
        return []


def _run_player(command: list[str]) -> None:
    """Wait for a player in the background thread, not the workflow."""
    subprocess.run(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )


def _play_sound(name: str, volume: float) -> None:
    path = _sound_path(name)
    filename = str(path)
    system = platform.system()

    # FFplay provides consistent format and volume support across platforms.
    commands = [
        [
            "ffplay", "-nodisp", "-autoexit", "-loglevel", "error",
            "-volume", str(round(volume * 100)), filename,
        ]
    ]

    if system == "Darwin":
        commands.append(["afplay", "-v", str(volume), filename])
    elif system == "Linux":
        commands.extend([
            ["paplay", f"--volume={round(volume * 65536)}", filename],
            ["aplay", filename],
        ])

    errors = []
    for command in commands:
        try:
            _run_player(command)
            return
        except (OSError, subprocess.CalledProcessError) as exc:
            errors.append(f"{command[0]}: {exc}")

    if system == "Windows":
        # Native fallbacks do not provide per-sound volume adjustment.
        try:
            if path.suffix.lower() == ".wav":
                import winsound

                winsound.PlaySound(filename, winsound.SND_FILENAME)
            else:
                os.startfile(filename)  # type: ignore[attr-defined]
            return
        except (OSError, RuntimeError) as exc:
            errors.append(f"Windows audio: {exc}")

    raise RuntimeError("; ".join(errors))


def _notify_worker(sound: str, volume: float) -> None:
    try:
        _play_sound(sound, volume)
    except (ValueError, OSError, RuntimeError) as exc:
        LOGGER.warning("Unable to play %r: %s", sound, exc)


def _schedule_sound(sound: str, volume: float) -> None:
    volume = max(0.0, min(1.0, float(volume)))
    if volume <= 0.0 or sound == NO_SOUNDS:
        return

    try:
        threading.Thread(
            target=_notify_worker,
            args=(sound, volume),
            name="ComfyUI-Ding",
            daemon=True,
        ).start()
    except RuntimeError as exc:
        LOGGER.warning("Unable to start audio playback: %s", exc)


def _notify_workflow_failure(prompt: dict) -> None:
    """Read failure settings from the failed prompt, not a previously run node."""
    notified = set()

    for node in prompt.values():
        if node.get("class_type") != "ComfyUI-Ding":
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

        settings = (sound, max(0.0, min(1.0, float(volume))))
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
        sound_tooltip = "Accepts WAV, MP3, and OGG."
        failure_tooltip = "Plays if any node causes the submitted workflow to fail."

        return {
            "required": {
                "*": (ANY, {"tooltip": "Any input; passed through unchanged."}),
                "Success": (choices, {
                    "default": DEFAULT_SUCCESS if DEFAULT_SUCCESS in choices else choices[0],
                    "tooltip": sound_tooltip,
                    "alt_text": sound_tooltip,
                }),
                "Failure": (choices, {
                    "default": DEFAULT_FAILURE if DEFAULT_FAILURE in choices else choices[0],
                    "tooltip": failure_tooltip,
                    "alt_text": failure_tooltip,
                }),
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
        _schedule_sound(Success, Volume)
        return (kwargs["*"],)


NODE_CLASS_MAPPINGS = {"ComfyUI-Ding": ComfyUIDing}
NODE_DISPLAY_NAME_MAPPINGS = {"ComfyUI-Ding": "ComfyUI-Ding"}
