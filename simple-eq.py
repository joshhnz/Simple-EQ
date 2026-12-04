import json
from pathlib import Path
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gst", "1.0")
gi.require_version("Peas", "1.0")
gi.require_version("RB", "3.0")

from gi.repository import Gio, GLib, GObject, Gst, Gtk, Peas, RB


BAND_LABELS = [
    "31 Hz",
    "62 Hz",
    "125 Hz",
    "250 Hz",
    "500 Hz",
    "1 kHz",
    "2 kHz",
    "4 kHz",
    "8 kHz",
    "16 kHz",
]

BASE_WIDTH = 850
BASE_HEIGHT = 580
WINDOW_SCALE = 1.0

BUILTIN_PRESETS = {
    "Flat": [0.0] * 10,
    "Rock": [4.5, 3.5, 1.5, -1.0, -2.0, -1.0, 1.5, 3.5, 4.5, 5.0],
    "Classical": [4.0, 3.0, 2.0, 1.0, -1.0, -1.0, 0.0, 2.0, 3.0, 4.0],
    "Pop": [-1.5, 0.0, 2.5, 4.0, 4.5, 3.0, 1.0, 0.0, 1.5, 2.5],
    "Acoustic": [3.5, 3.0, 1.5, 0.5, 1.5, 2.0, 2.5, 3.5, 3.0, 2.0],
    "Electronic": [5.0, 4.5, 2.0, 0.0, -2.0, 1.5, 1.0, 3.0, 4.5, 5.0],
    "Jazz": [3.5, 2.5, 1.0, 1.5, -1.5, -1.5, 0.0, 1.5, 2.5, 3.5],
    "Reduce Bass": [-6.0, -5.0, -3.5, -2.0, -0.5, 0.0, 0.0, 0.0, 0.0, 0.0],
    "Treble Reducer": [0.0, 0.0, 0.0, 0.0, 0.0, -1.0, -2.0, -3.5, -5.0, -6.0],
    "Bass Boost": [6.0, 5.0, 4.0, 2.0, 0.5, 0.0, 0.0, 0.0, 0.0, 0.0],
    "Treble Boost": [0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 2.5, 4.0, 5.5, 6.5],
    "V-Shape": [5.5, 4.0, 2.0, -1.0, -2.5, -2.0, 0.0, 2.5, 4.5, 5.5],
    "Vocal Clarity": [-2.0, -1.0, 0.0, 2.0, 4.0, 4.5, 3.5, 1.5, 0.0, -1.0],
}

GENRE_RULES = [
    (("rock", "metal", "punk", "grunge", "alternative"), "Rock"),
    (("classical", "orchestra", "symphony", "baroque", "opera", "chamber"), "Classical"),
    (("pop", "synth-pop", "indie pop"), "Pop"),
    (("acoustic", "folk", "singer-songwriter", "country", "unplugged"), "Acoustic"),
    (("electronic", "edm", "techno", "house", "trance", "dubstep", "drum and bass", "dnb"), "Electronic"),
    (("jazz", "blues", "swing", "bebop", "soul", "funk"), "Jazz"),
]

ACCEL = ["<Control><Alt>e"]


class SimpleEqualizerPlugin(GObject.Object, Peas.Activatable):
    __gtype_name__ = "SimpleEqualizerPlugin"
    object = GObject.Property(type=GObject.Object)

    def __init__(self):
        super().__init__()
        self._eq_element = None
        self._player = None
        self._shell_player = None
        self._player_signal_ids = []
        self._filter_added = False
        self._window = None
        self._preset_combo = None
        self._add_preset_btn = None
        self._remove_preset_btn = None
        self._reset_btn = None
        self._eq_switch = None
        self._eq_label = None
        self._mode_switch = None
        self._mode_label = None
        self._status_label = None
        self._scales = []
        self._updating_ui = False
        self._eq_enabled = True
        self._auto_mode = False
        self._config_path = Path(GLib.get_user_config_dir()) / "rhythmbox" / "simple-eq.json"
        self._manual_gains = [0.0] * 10
        self._active_gains = [0.0] * 10
        self._custom_presets = {}
        self._action = None
        self._app = None
        self._eq_button = None
        self._eq_button_parent = None

    def _all_presets(self):
        merged = dict(BUILTIN_PRESETS)
        for name, gains in self._custom_presets.items():
            merged[name] = gains
        return merged

    def _preset_names(self):
        return list(self._all_presets().keys())

    def do_activate(self):
        self._load_config()
        self._active_gains = list(self._manual_gains)

        self._eq_element = Gst.ElementFactory.make("equalizer-10bands", "rb-simple-eq")
        if self._eq_element is None:
            print("Simple EQ: GStreamer element 'equalizer-10bands' not found.")
            return

        self._attach_to_player()
        self._connect_song_signals()
        self._build_window()
        self._set_mode_state(self._auto_mode, save=False)
        self._set_eq_enabled_state(self._eq_enabled, save=False)
        self._register_shortcut_and_button()
        self._open_window()

    def do_deactivate(self):
        self._save_config()
        self._disconnect_song_signals()
        self._unregister_shortcut_and_button()

        if self._window is not None:
            self._window.destroy()
            self._window = None

        self._preset_combo = None
        self._add_preset_btn = None
        self._remove_preset_btn = None
        self._reset_btn = None
        self._eq_switch = None
        self._eq_label = None
        self._mode_switch = None
        self._mode_label = None
        self._status_label = None
        self._detach_from_player()
        self._eq_element = None
        self._scales = []

    def _scaled_dimensions(self):
        width = int(round(BASE_WIDTH * WINDOW_SCALE))
        height = int(round(BASE_HEIGHT * WINDOW_SCALE))
        return width, height

    def _open_window(self):
        if self._window is None:
            return
        width, height = self._scaled_dimensions()
        self._sync_preset_combo()
        self._window.resize(width, height)
        self._window.show_all()
        self._window.present()

    def _toggle_window(self, *_args):
        if self._window is None:
            return
        if self._window.get_visible():
            self._window.hide()
        else:
            self._open_window()

    def _find_header_or_bar(self, widget):
        if widget is None:
            return None
        if isinstance(widget, (Gtk.HeaderBar, Gtk.Toolbar)):
            return widget
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                found = self._find_header_or_bar(child)
                if found is not None:
                    return found
        return None

    def _register_shortcut_and_button(self):
        app = Gio.Application.get_default()
        if isinstance(app, Gtk.Application):
            self._app = app
            action = Gio.SimpleAction.new("simple-eq-toggle", None)
            action.connect("activate", self._toggle_window)
            app.add_action(action)
            app.set_accels_for_action("app.simple-eq-toggle", ACCEL)
            self._action = action

        shell = self.object
        main_win = getattr(shell.props, "window", None) if shell is not None else None
        target = self._find_header_or_bar(main_win)
        if target is not None:
            btn = Gtk.Button.new_with_label("EQ")
            btn.set_tooltip_text("Toggle Graphic Equalizer (Ctrl+Alt+E)")
            btn.connect("clicked", self._toggle_window)
            if isinstance(target, Gtk.HeaderBar):
                target.pack_end(btn)
            elif isinstance(target, Gtk.Toolbar):
                tool_item = Gtk.ToolItem()
                tool_item.add(btn)
                target.insert(tool_item, -1)
                btn = tool_item
            btn.show_all()
            self._eq_button = btn
            self._eq_button_parent = target

    def _unregister_shortcut_and_button(self):
        if self._eq_button is not None and self._eq_button_parent is not None:
            try:
                self._eq_button_parent.remove(self._eq_button)
            except Exception:
                pass
        self._eq_button = None
        self._eq_button_parent = None

        if self._app is not None and self._action is not None:
            try:
                self._app.set_accels_for_action("app.simple-eq-toggle", [])
                self._app.remove_action("simple-eq-toggle")
            except Exception:
                pass
        self._action = None
        self._app = None

    def _get_shell_player(self):
        shell = self.object
        if shell is None:
            return None
        return shell.props.shell_player

    def _get_player(self):
        shell_player = self._get_shell_player()
        if shell_player is None:
            return None
        return shell_player.get_property("player")

    def _attach_to_player(self):
        self._player = self._get_player()
        if self._player is not None and hasattr(self._player, "add_filter"):
            try:
                self._player.add_filter(self._eq_element)
                self._filter_added = True
            except Exception as exc:
                print(f"Simple EQ: failed to add GStreamer filter: {exc}")
                self._filter_added = False

    def _detach_from_player(self):
        if self._player is not None and self._filter_added and self._eq_element is not None:
            if hasattr(self._player, "remove_filter"):
                try:
                    self._player.remove_filter(self._eq_element)
                except Exception as exc:
                    print(f"Simple EQ: failed to remove GStreamer filter: {exc}")
        self._filter_added = False
        self._player = None

    def _connect_song_signals(self):
        sp = self._get_shell_player()
        if sp is None:
            return
        self._shell_player = sp
        for sig_name, cb in (
            ("playing-song-changed", self._on_playing_song_changed),
            ("playing-song-property-changed", self._on_playing_song_property_changed),
        ):
            try:
                sid = sp.connect(sig_name, cb)
                self._player_signal_ids.append(sid)
            except Exception:
                pass

    def _disconnect_song_signals(self):
        if self._shell_player is not None:
            for sid in self._player_signal_ids:
                try:
                    self._shell_player.disconnect(sid)
                except Exception:
                    pass
        self._player_signal_ids = []
        self._shell_player = None

    def _get_playing_genre(self):
        sp = self._get_shell_player()
        if sp is None:
            return ""
        try:
            entry = sp.get_playing_entry()
        except Exception:
            entry = None
        if entry is None:
            return ""
        try:
            prop_type = getattr(RB.RhythmDBPropType, "GENRE", None)
            genre = entry.get_string(prop_type) if prop_type is not None else entry.get_string("genre")
            return (genre or "").strip()
        except Exception:
            return ""

    def _preset_for_genre(self, genre_text):
        lowered = genre_text.lower()
        for keywords, preset_name in GENRE_RULES:
            if any(kw in lowered for kw in keywords):
                return preset_name
        return "Flat"

    def _apply_auto_eq_for_current_track(self):
        genre = self._get_playing_genre()
        preset_name = self._preset_for_genre(genre)
        gains = self._all_presets()[preset_name]
        self._apply_gains(gains, persist_manual=False)
        if self._status_label is not None and self._eq_enabled:
            if genre:
                self._status_label.set_text(f"Auto: {genre} -> {preset_name}")
            else:
                self._status_label.set_text(f"Auto: No genre -> {preset_name}")

    def _apply_gains_to_gst(self):
        if self._eq_element is None:
            return
        gains_to_apply = self._active_gains if self._eq_enabled else [0.0] * 10
        for idx, gain in enumerate(gains_to_apply):
            self._eq_element.set_property(f"band{idx}", float(gain))

    def _update_remove_button_sensitivity(self):
        if self._remove_preset_btn is None:
            return
        controls_active = self._eq_enabled and not self._auto_mode
        active_name = self._preset_combo.get_active_text() if self._preset_combo is not None else None
        is_custom = bool(active_name and active_name in self._custom_presets)
        self._remove_preset_btn.set_sensitive(controls_active and is_custom)

    def _populate_preset_combo(self):
        if self._preset_combo is None:
            return
        self._updating_ui = True
        try:
            self._preset_combo.remove_all()
            for name in self._preset_names():
                self._preset_combo.append_text(name)
        finally:
            self._updating_ui = False
        self._sync_preset_combo()

    def _sync_preset_combo(self):
        if self._preset_combo is None:
            return
        presets = self._all_presets()
        self._updating_ui = True
        try:
            for idx, name in enumerate(self._preset_names()):
                if presets[name] == self._active_gains:
                    self._preset_combo.set_active(idx)
                    break
            else:
                self._preset_combo.set_active(-1)
        finally:
            self._updating_ui = False
        self._update_remove_button_sensitivity()

    def _apply_gains(self, gains, persist_manual=True):
        clamped = [max(-12.0, min(12.0, round(float(g), 1))) for g in gains[:10]]
        while len(clamped) < 10:
            clamped.append(0.0)

        self._active_gains = clamped
        if persist_manual:
            self._manual_gains = list(clamped)
            self._save_config()

        self._apply_gains_to_gst()

        self._updating_ui = True
        try:
            for scale, gain in zip(self._scales, self._active_gains):
                scale.set_value(gain)
        finally:
            self._updating_ui = False
        self._sync_preset_combo()

    def _on_add_preset_clicked(self, _button):
        if self._auto_mode or not self._eq_enabled:
            return

        dialog = Gtk.Dialog(
            title="New Equalizer Preset",
            transient_for=self._window,
            flags=Gtk.DialogFlags.MODAL,
        )
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        save_btn = dialog.add_button("Save", Gtk.ResponseType.OK)
        save_btn.get_style_context().add_class("suggested-action")
        dialog.set_default_response(Gtk.ResponseType.OK)
        dialog.set_border_width(12)

        box = dialog.get_content_area()
        box.set_spacing(8)

        label = Gtk.Label(label="Enter a name for the current EQ curve:")
        label.set_xalign(0.0)
        box.pack_start(label, False, False, 0)

        entry = Gtk.Entry()
        entry.set_placeholder_text("e.g. Late Night or Car Stereo")
        entry.set_activates_default(True)
        box.pack_start(entry, False, False, 0)

        dialog.show_all()
        response = dialog.run()
        name = entry.get_text().strip()
        dialog.destroy()

        if response != Gtk.ResponseType.OK or not name:
            return

        if name in BUILTIN_PRESETS:
            err = Gtk.MessageDialog(
                transient_for=self._window,
                flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.WARNING,
                buttons=Gtk.ButtonsType.OK,
                text=f"'{name}' is a built-in preset name.",
            )
            err.format_secondary_text("Please choose a different name for your custom preset.")
            err.run()
            err.destroy()
            return

        gains = [max(-12.0, min(12.0, round(float(g), 1))) for g in self._active_gains[:10]]
        while len(gains) < 10:
            gains.append(0.0)

        self._custom_presets[name] = gains
        self._manual_gains = list(gains)
        self._save_config()
        self._populate_preset_combo()
        if self._status_label is not None:
            self._status_label.set_text(f"Saved custom preset: {name}")

    def _on_remove_preset_clicked(self, _button):
        if self._auto_mode or not self._eq_enabled or self._preset_combo is None:
            return

        active_name = self._preset_combo.get_active_text()
        if not active_name or active_name not in self._custom_presets:
            return

        was_active_curve = self._custom_presets[active_name] == self._active_gains
        del self._custom_presets[active_name]
        self._save_config()
        self._populate_preset_combo()

        if was_active_curve:
            self._apply_gains(BUILTIN_PRESETS["Flat"], persist_manual=True)

        if self._status_label is not None:
            self._status_label.set_text(f"Removed custom preset: {active_name}")

    def _set_eq_enabled_state(self, enabled, save=True):
        self._eq_enabled = bool(enabled)
        if save:
            self._save_config()

        self._apply_gains_to_gst()

        controls_active = self._eq_enabled and not self._auto_mode
        self._updating_ui = True
        try:
            if self._eq_switch is not None:
                self._eq_switch.set_active(self._eq_enabled)
            if self._eq_label is not None:
                self._eq_label.set_text("EQ On" if self._eq_enabled else "EQ Off")
            if self._mode_switch is not None:
                self._mode_switch.set_sensitive(self._eq_enabled)
            if self._mode_label is not None:
                self._mode_label.set_sensitive(self._eq_enabled)
            if self._preset_combo is not None:
                self._preset_combo.set_sensitive(controls_active)
            if self._add_preset_btn is not None:
                self._add_preset_btn.set_sensitive(controls_active)
            if self._reset_btn is not None:
                self._reset_btn.set_sensitive(controls_active)
            for scale in self._scales:
                scale.set_sensitive(controls_active)
            if self._status_label is not None:
                if not self._eq_enabled:
                    self._status_label.set_text("EQ bypassed (Off)")
                elif self._auto_mode:
                    genre = self._get_playing_genre()
                    preset_name = self._preset_for_genre(genre)
                    self._status_label.set_text(
                        f"Auto: {genre or 'No genre'} -> {preset_name}"
                    )
                else:
                    self._status_label.set_text("Manual mode")
        finally:
            self._updating_ui = False
        self._update_remove_button_sensitivity()

    def _set_mode_state(self, auto_enabled, save=True):
        self._auto_mode = bool(auto_enabled)
        if save:
            self._save_config()

        controls_active = self._eq_enabled and not self._auto_mode
        self._updating_ui = True
        try:
            if self._mode_switch is not None:
                self._mode_switch.set_active(self._auto_mode)
            if self._mode_label is not None:
                self._mode_label.set_text("Auto" if self._auto_mode else "Manual")
            if self._preset_combo is not None:
                self._preset_combo.set_sensitive(controls_active)
            if self._add_preset_btn is not None:
                self._add_preset_btn.set_sensitive(controls_active)
            if self._reset_btn is not None:
                self._reset_btn.set_sensitive(controls_active)
            for scale in self._scales:
                scale.set_sensitive(controls_active)
        finally:
            self._updating_ui = False
        self._update_remove_button_sensitivity()

        if self._auto_mode:
            self._apply_auto_eq_for_current_track()
        else:
            if self._status_label is not None and self._eq_enabled:
                self._status_label.set_text("Manual mode")
            self._apply_gains(self._manual_gains, persist_manual=False)

    def _on_eq_switch_set(self, switch, _state):
        if self._updating_ui:
            return False
        self._set_eq_enabled_state(switch.get_active(), save=True)
        return False

    def _on_mode_switch_set(self, switch, _state):
        if self._updating_ui:
            return False
        self._set_mode_state(switch.get_active(), save=True)
        return False

    def _on_playing_song_changed(self, _shell_player, _entry):
        if self._auto_mode:
            self._apply_auto_eq_for_current_track()

    def _on_playing_song_property_changed(self, _shell_player, _uri, prop_name, _old, _new):
        if self._auto_mode and prop_name == "genre":
            self._apply_auto_eq_for_current_track()

    def _on_scale_changed(self, scale, band_index):
        if self._updating_ui or self._auto_mode or not self._eq_enabled:
            return
        val = round(scale.get_value(), 1)
        self._active_gains[band_index] = val
        self._manual_gains[band_index] = val
        if self._eq_element is not None:
            self._eq_element.set_property(f"band{band_index}", float(val))
        self._save_config()
        self._sync_preset_combo()

    def _on_preset_changed(self, combo):
        self._update_remove_button_sensitivity()
        if self._updating_ui or self._auto_mode or not self._eq_enabled:
            return
        active = combo.get_active_text()
        presets = self._all_presets()
        if active in presets:
            self._apply_gains(presets[active], persist_manual=True)

    def _on_reset_clicked(self, _button):
        if self._auto_mode or not self._eq_enabled:
            return
        self._apply_gains(BUILTIN_PRESETS["Flat"], persist_manual=True)

    def _on_window_delete(self, window, _event):
        window.hide()
        return True

    def _build_window(self):
        width, height = self._scaled_dimensions()
        win = Gtk.Window(title="Graphic Equalizer")
        win.set_default_size(width, height)
        win.set_border_width(12)
        win.connect("delete-event", self._on_window_delete)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        win.add(root)

        top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        root.pack_start(top_bar, False, False, 0)

        eq_label = Gtk.Label(label="EQ On")
        top_bar.pack_start(eq_label, False, False, 0)
        self._eq_label = eq_label

        eq_switch = Gtk.Switch()
        eq_switch.set_active(True)
        eq_switch.set_tooltip_text("Turn the equalizer filter on or off")
        eq_switch.connect("state-set", self._on_eq_switch_set)
        top_bar.pack_start(eq_switch, False, False, 0)
        self._eq_switch = eq_switch

        mode_label = Gtk.Label(label="Manual")
        top_bar.pack_start(mode_label, False, False, 8)
        self._mode_label = mode_label

        mode_switch = Gtk.Switch()
        mode_switch.set_tooltip_text("Switch between Manual EQ and Auto EQ by track genre")
        mode_switch.connect("state-set", self._on_mode_switch_set)
        top_bar.pack_start(mode_switch, False, False, 0)
        self._mode_switch = mode_switch

        preset_label = Gtk.Label(label="Preset:")
        top_bar.pack_start(preset_label, False, False, 8)

        preset_combo = Gtk.ComboBoxText()
        for name in self._preset_names():
            preset_combo.append_text(name)
        preset_combo.set_active(0)
        preset_combo.connect("changed", self._on_preset_changed)
        top_bar.pack_start(preset_combo, False, False, 0)
        self._preset_combo = preset_combo

        add_preset_btn = Gtk.Button.new_with_label("+")
        add_preset_btn.set_tooltip_text("Save current EQ curve as a custom preset")
        add_preset_btn.connect("clicked", self._on_add_preset_clicked)
        top_bar.pack_start(add_preset_btn, False, False, 0)
        self._add_preset_btn = add_preset_btn

        remove_preset_btn = Gtk.Button.new_with_label("-")
        remove_preset_btn.set_tooltip_text("Remove selected custom preset")
        remove_preset_btn.set_sensitive(False)
        remove_preset_btn.connect("clicked", self._on_remove_preset_clicked)
        top_bar.pack_start(remove_preset_btn, False, False, 0)
        self._remove_preset_btn = remove_preset_btn

        reset_btn = Gtk.Button(label="Reset")
        reset_btn.connect("clicked", self._on_reset_clicked)
        top_bar.pack_end(reset_btn, False, False, 0)
        self._reset_btn = reset_btn

        status_label = Gtk.Label(label="Manual mode")
        status_label.set_xalign(0.0)
        root.pack_start(status_label, False, False, 0)
        self._status_label = status_label

        bands_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        bands_box.set_homogeneous(True)
        root.pack_start(bands_box, True, True, 0)

        self._scales = []
        for idx, label_text in enumerate(BAND_LABELS):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            bands_box.pack_start(col, True, True, 0)

            scale = Gtk.Scale.new_with_range(Gtk.Orientation.VERTICAL, -12.0, 12.0, 0.5)
            scale.set_inverted(True)
            scale.set_value(self._active_gains[idx])
            scale.set_draw_value(True)
            scale.set_value_pos(Gtk.PositionType.BOTTOM)
            scale.add_mark(0.0, Gtk.PositionType.RIGHT, None)
            scale.connect("value-changed", self._on_scale_changed, idx)
            col.pack_start(scale, True, True, 0)

            lbl = Gtk.Label(label=label_text)
            lbl.set_line_wrap(True)
            col.pack_start(lbl, False, False, 0)

            self._scales.append(scale)

        self._window = win

    def _load_config(self):
        self._custom_presets = {}
        try:
            if self._config_path.exists():
                data = json.loads(self._config_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    gains = data.get("manual_gains", [0.0] * 10)
                    if isinstance(gains, list) and len(gains) == 10:
                        self._manual_gains = [max(-12.0, min(12.0, round(float(x), 1))) for x in gains]
                    self._auto_mode = bool(data.get("auto_mode", False))
                    self._eq_enabled = bool(data.get("eq_enabled", True))
                    raw_custom = data.get("custom_presets", {})
                    if isinstance(raw_custom, dict):
                        for pname, pgains in raw_custom.items():
                            if (
                                isinstance(pname, str)
                                and pname.strip()
                                and pname not in BUILTIN_PRESETS
                                and isinstance(pgains, list)
                                and len(pgains) == 10
                            ):
                                self._custom_presets[pname.strip()] = [
                                    max(-12.0, min(12.0, round(float(x), 1))) for x in pgains
                                ]
                elif isinstance(data, list) and len(data) == 10:
                    self._manual_gains = [max(-12.0, min(12.0, round(float(x), 1))) for x in data]
        except Exception:
            self._manual_gains = [0.0] * 10
            self._auto_mode = False
            self._eq_enabled = True
            self._custom_presets = {}

    def _save_config(self):
        try:
            self._config_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "manual_gains": self._manual_gains,
                "auto_mode": self._auto_mode,
                "eq_enabled": self._eq_enabled,
                "custom_presets": self._custom_presets,
            }
            self._config_path.write_text(json.dumps(payload), encoding="utf-8")
        except Exception as exc:
            print(f"Simple EQ: failed to save config: {exc}")