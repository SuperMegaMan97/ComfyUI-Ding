# 🔔 ComfyUI-Ding

<p align="center">
  <img src="https://github.com/SuperMegaMan97/ComfyUI-Ding/blob/main/Icon.webp" alt="ComfyUI-TreeStyles icon" width="256" />
</p>

**A little sound to let you know when your workflow is done.**

Ever start a generation in ComfyUI, switch to another window, and forget to check back? ComfyUI-Ding is a lightweight notification node that lets you hear when your workflow reaches a particular point or fails anywhere during execution.

Drop it into your workflow, pick a sound, set your volume, and get back to whatever you were doing.

---

## ✨ Features

- **Universal connection** — accepts any ComfyUI data type and passes it through unchanged.
- **Custom notification sounds** — choose from the included sounds or add your own WAV, MP3 or OGG files.
- **Workflow-wide failure alerts** — hear an error notification even if Ding never gets a chance to execute.
- **Adjustable volume** — turn the sound up, down, or mute it altogether.
- **Non-blocking playback** — your workflow doesn't need to wait for the sound to finish.
- **Cross-platform playback** — supports Windows, Linux and macOS through available system audio players.
- **Lightweight** — no additional Python packages or AI models required.

## 📦 Installation

1. Download this repository using **Code → Download ZIP** on GitHub, or clone it using the repository's Git URL.
2. Extract or clone the `ComfyUI-Ding` folder into your ComfyUI `custom_nodes` directory.
3. Restart ComfyUI.

Your installation should look something like this:

```text
ComfyUI/
└── custom_nodes/
    └── ComfyUI-Ding/
        ├── __init__.py
        ├── nodes.py
        └── Sounds/
            ├── Fail.wav
            ├── Tuturu.wav
            └── Wow.wav
```

**Recommended:** Install FFmpeg with `ffplay` available on your system's PATH for the most consistent audio format and volume support.

## 🎛️ How to use

Search for **ComfyUI-Ding** in the node menu, or find it under `utils/audio`.

Connect the output of the node you want to monitor to the `*` input on ComfyUI-Ding.

For example:

```text
KSampler → VAE Decode → Save Image
                  └──→ ComfyUI-Ding 🔔
```

In this example, the notification plays when Ding executes after receiving the decoded image. The Save Image node can continue independently. If you want the sound at a different stage of your workflow, simply move the connection.

ComfyUI-Ding also has a universal output, so you can place it directly between compatible nodes without changing the data flowing through them.

### Node settings

| Setting | Description |
| :--- | :--- |
| `*` | Any input type. The same data is returned through the output. |
| **Success** | Sound played during normal execution. |
| **Failure** | Sound played if the submitted workflow fails during execution. |
| **Volume** | Playback volume from 0.00 (muted) to 1.00 (100%). Defaults to 0.75. |

> [!NOTE]
> The Success sound plays when Ding executes, rather than after every branch of a workflow has finished. The Failure sound is independent: it plays if ComfyUI reports an execution failure anywhere in a submitted workflow containing Ding, including upstream nodes and other branches. Manual interruptions, prompts rejected before execution, and audio playback errors are not workflow failures.

To receive failure notifications, keep **Failure** and **Volume** as direct widget values so the settings are available even if execution stops before Ding is reached. If multiple Ding nodes use identical failure sounds and volumes, the alert plays only once per failed prompt.

## 🎵 Add your own sounds

There are three sounds included to get you started: **Wow**, **Tuturu** and **Fail**.

Want something more personal? Add your audio files to:

```text
ComfyUI/custom_nodes/ComfyUI-Ding/Sounds/
```

Supported file extensions:

| WAV | MP3 | OGG |
| :---: | :---: | :---: |
| `.wav` | `.mp3` | `.ogg` |

Restart ComfyUI after adding or removing files to refresh the sound selection, then choose the sound you want from the dropdown.

You can use the same sound for both settings, or select different sounds for each.

## 🔊 Audio playback

Ding plays audio on the machine running the ComfyUI server, not through your web browser.

That means it works best with a local ComfyUI installation. If you use ComfyUI remotely or in a container, the server needs access to a working audio device or audio service.

Ding tries `ffplay` first. If it is unavailable or reports an error, Ding tries the following system playback options:

| Operating system | Fallback |
| :--- | :--- |
| Windows | Built-in WAV playback; system-associated player for MP3 and OGG. |
| Linux | `paplay` or `aplay`, depending on availability. |
| macOS | `afplay`. |

Supported formats and volume control may vary with the fallback player. Use `ffplay` for consistent volume adjustment across all three supported formats.

## 🛠️ Troubleshooting

**I can't find the node.**  
Check that the folder is directly inside `custom_nodes` and restart ComfyUI.

**My sound isn't playing.**  
Check the Volume setting, make sure your device isn't muted, and verify that `ffplay` or a compatible system audio player is installed on the machine running ComfyUI.

**My custom sounds aren't showing up.**  
Make sure they are placed directly inside the `Sounds` folder, have a supported extension, and that ComfyUI has been restarted.

**Ding doesn't play on every queued run.**  
ComfyUI may reuse cached node results when inputs haven't changed. A sound is triggered only when Ding actually executes.

---

**Happy generating!** 🔔
