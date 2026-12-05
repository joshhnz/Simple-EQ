# Rhythmbox Simple EQ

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
   chmod +x install.sh
   ./install.sh
