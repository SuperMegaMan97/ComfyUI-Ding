# 🔔 ComfyUI-Ding

<div align="right">
  <a href="https://ko-fi.com/supermegaman">
    <img src="https://img.shields.io/badge/Ko--fi-F16061?style=flat&logo=ko-fi&logoColor=white" alt="Ko-fi" height="24" />
  </a>
</div>

<p align="center">
  <img src="Icon.webp" alt="ComfyUI-Ding icon" width="256" />
</p>

Hear when your workflow reaches a step or fails anywhere during execution. Ding accepts any input and passes it through unchanged while the sound plays in the background.

## Installation

Extract or clone this repository into `ComfyUI/custom_nodes/ComfyUI-Ding/`, then restart ComfyUI. No extra Python packages are required.

For consistent format and volume support, install FFmpeg and make sure `ffplay` is on your PATH.

## Using Ding

Search for **ComfyUI-Ding** under **utils/audio**. Connect the output you want to monitor to the `*` input. You can also insert Ding between two nodes.

For example, connect **VAE Decode** to **Ding**, then **Ding** to **Save Image**. You’ll hear the success sound after decoding, before the image is saved.

| Setting | Default | What it does |
| --- | --- | --- |
| Success | `Ding.mp3` | Plays when Ding runs. Cached results can skip playback. |
| Failure | `Fail.mp3` | Plays on execution errors, even before Ding runs or on another branch. |
| Volume | `0.75` | Controls both sounds from 0 (muted) to 1 (full volume). |

Keep **Failure** and **Volume** as direct widget values so Ding can read them if an earlier node fails. Identical failure sounds at the same volume play once per failed prompt. Manual cancellations and prompts rejected before execution stay silent.

## Custom sounds and playback

Add MP3, WAV, or OGG files directly to the `Sounds/` folder and restart ComfyUI to refresh the menus.

Audio plays on the **ComfyUI server**. If you use a remote server or container, check its audio device and mixer. If `ffplay` fails, Ding tries system players on Windows, Linux, and macOS. Format and volume support vary by player.
