# Dell G3 3590 GPU Temperature Overlay

Desktop overlay for Windows 10/11. It displays the NVIDIA GPU temperature above a stylized, rotatable 3D model of the Dell G3 3590.

## Features
- Borderless, topmost desktop window with transparent background.
- Stylized 3D laptop model with gentle levitation and idle rotation.
- Drag with the left mouse button to rotate the model.
- Shift + left-drag to move the overlay.
- Mouse wheel to zoom.
- Right-click menu to reset the view, refresh GPU temperature, or exit.
- GPU temperature and name are read using NVIDIA `nvidia-smi`; no telemetry is transmitted.

## Requirements
- Windows 10 or Windows 11.
- NVIDIA GPU and a working NVIDIA driver that provides `nvidia-smi`.
- Python 3.12 only if building locally.

## Build locally
Run `build_windows.bat`. The executable will be written to `dist/DellG3_GPU_Temp.exe`.

## GitHub Actions
The workflow **Build Windows EXE** runs on every push, on pull requests, and manually via **Actions → Build Windows EXE → Run workflow**. Download the executable from the run's **Artifacts** section. Pushing a tag like `v1.0.0` also creates a GitHub Release with the EXE attached.

## Notes
If `nvidia-smi` is missing or the driver does not expose a temperature reading, the app displays `--°C`. The app does not overclock or change GPU settings.
