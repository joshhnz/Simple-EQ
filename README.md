# Rhythmbox Simple EQ

<p align="center">
  <img src="assets/logo.png" alt="Project Logo" width="400">
</p>

A lightweight Python graphic equalizer plugin for the Rhythmbox music player, featuring quick genre presets and bass/treble reducers.

## Features
- **Graphic Equalizer:** Adjust frequency bands directly inside Rhythmbox.
- **Genre Presets:** Built-in EQ curves for Rock, Classical, Pop, Acoustic, Electronic, and Jazz.
- **Bass & Treble Reducers:** Quick controls to tame heavy low-end or harsh highs.
- **Streamlined Access:** Designed for fast access without digging through nested preferences menus.

## Project Files
- `simple-eq.plugin` — Rhythmbox plugin metadata descriptor.
- `simple-eq.py` — Main Python plugin implementation.
- `install.sh` — Helper script for setup/installation.

## Installation

### Option 1: Using the Setup Script
1. Clone this repository:
   ```bash
   git clone [https://github.com/joshhnz/Simple-EQ.git](https://github.com/joshhnz/Simple-EQ.git)
   cd Simple-EQ

2. Make the installer executable and run it:
   ```bash
   chmod +x install.sh
   ./install.sh

4. Restart Rhythmbox, open Tools > Plugins (or the app menu > Plugins) and enable Simple EQ.

### Option 2: Manual installation

1. Copy simple-eq.plugin and simple-eq.py files into your local Rhythmbox plugins directory:
   ```bash
   mkdir -p ~/.local/share/rhythmbox/plugins/simple-eq
   cp simple-eq.plugin simple-eq.py ~/.local/share/rhythmbox/plugins/simple-eq/

3. Restart Rhythmbox, open Tools > Plugins (or the app menu > Plugins) and enable Simple EQ.
