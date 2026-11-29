# A part of the "eSpeak NG US Accent" NVDA add-on (espeak_glm project).
# Copyright (C) 2026 mortezashamloo / espeak_glm
# This file is covered by the GNU General Public License.
#
# Settings panel + quick gestures for the espeak_glm eSpeak engine:
#   - accent of English words inside Persian text: American (us) / British (uk)
#   - emoji reading modes for Persian text: off / flags only / all
#
# The engine (synthDrivers/espeakNGUS) reads these values through environment
# variables at translation time, so changes take effect immediately for new
# speech; neither NVDA nor the synthesizer needs a restart.

import wx  # noqa: I001
import globalPluginHandler
import config
import gui
import ui
from logHandler import log
from scriptHandler import script

from synthDrivers.espeakNGUS import _espeak_faus

try:
    from gui.settingsDialogs import NVDASettingsDialog, SettingsPanel
except ImportError:  # very old NVDA releases
    NVDASettingsDialog = None
    SettingsPanel = object


def _cfgGet(key, default):
    try:
        return str(config.conf["espeakNGUS"][key]).lower()
    except Exception:
        return default


def _cfgSet(key, value):
    try:
        try:
            section = config.conf["espeakNGUS"]
        except KeyError:
            config.conf["espeakNGUS"] = {}
            section = config.conf["espeakNGUS"]
        section[key] = value
    except Exception:
        log.error("Could not save espeakNGUS config key %s", key, exc_info=True)


_ACCENT_VALUES = ("us", "uk")
_EMOJI_VALUES = ("off", "flags", "all")

# Translators: choices for the accent of English words inside Persian text.
_ACCENT_LABELS = {
    "us": _("American accent (default)"),
    "uk": _("British accent (like NVDA's built-in eSpeak)"),
}
# Translators: choices for the emoji reading mode in Persian text.
_EMOJI_LABELS = {
    "off": _("Off (default)"),
    "flags": _("Flag emojis only"),
    "all": _("All emojis"),
}
# Translators: spoken confirmation messages when toggling with gestures.
_EMOJI_MESSAGES = {
    "off": _("Emoji reading in Persian text: off"),
    "flags": _("Emoji reading in Persian text: flags only"),
    "all": _("Emoji reading in Persian text: all emojis"),
}


if SettingsPanel is not object:

    class EspeakNGUSPanel(SettingsPanel):
        # Translators: title of the settings panel of the eSpeak NG US Accent add-on.
        title = _("eSpeak NG US Accent")

        def makeSettings(self, settingsSizer):
            sHelper = gui.guiHelper.BoxSizerHelper(self, sizer=settingsSizer)
            accent = _cfgGet("accent", "us")
            if accent not in _ACCENT_VALUES:
                accent = "us"
            emoji = _cfgGet("emoji", "off")
            if emoji not in _EMOJI_VALUES:
                emoji = "off"
            self.accentList = sHelper.addLabeledControl(
                # Translators: label of the accent selection combo box.
                _("Accent of English &words inside Persian text"),
                wx.Choice,
                choices=[_ACCENT_LABELS[v] for v in _ACCENT_VALUES],
            )
            self.accentList.SetSelection(_ACCENT_VALUES.index(accent))
            self.emojiList = sHelper.addLabeledControl(
                # Translators: label of the emoji mode selection combo box.
                _("&Emoji reading in Persian text"),
                wx.Choice,
                choices=[_EMOJI_LABELS[v] for v in _EMOJI_VALUES],
            )
            self.emojiList.SetSelection(_EMOJI_VALUES.index(emoji))
            # Translators: explanation shown at the bottom of the add-on settings panel.
            sHelper.addItem(wx.StaticText(self, label=_(
                "Changes apply to new speech immediately; "
                "neither NVDA nor the synthesizer needs a restart.",
            )))

        def postSave(self):
            _cfgSet("accent", _ACCENT_VALUES[self.accentList.GetSelection()])
            _cfgSet("emoji", _EMOJI_VALUES[self.emojiList.GetSelection()])
            _espeak_faus.applyFaEnvironment()


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    # Translators: category of the scripts of this add-on in the Input gestures dialog.
    scriptCategory = _("eSpeak NG US Accent")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _espeak_faus.ensureFaConfigSpec()
        _espeak_faus.applyFaEnvironment()
        if NVDASettingsDialog is not None:
            try:
                # NVDA >= 2021.1 uses NVDASettingsDialog.categoryClasses;
                # very old releases used .dialogCategories.
                categories = getattr(NVDASettingsDialog, "categoryClasses", None) \
                    or getattr(NVDASettingsDialog, "dialogCategories", None)
                if categories is not None and EspeakNGUSPanel not in categories:
                    categories.append(EspeakNGUSPanel)
            except Exception:
                log.debugWarning("Could not register the espeakNGUS settings panel", exc_info=True)

    @script(
        # Translators: description of a script that toggles the English accent.
        description=_(
            "Toggles the accent of English words inside Persian text "
            "between American and British.",
        ),
        gesture="kb:NVDA+Alt+U",
        category=_("eSpeak NG US Accent"),
    )
    def script_toggleAccent(self, gesture):
        current = _cfgGet("accent", "us")
        new = "uk" if current == "us" else "us"
        _cfgSet("accent", new)
        _espeak_faus.applyFaEnvironment()
        ui.message(_ACCENT_LABELS[new])

    @script(
        # Translators: description of a script that cycles the emoji reading mode.
        description=_(
            "Cycles the emoji reading mode in Persian text between off, "
            "flags only, and all emojis.",
        ),
        gesture="kb:NVDA+Alt+E",
        category=_("eSpeak NG US Accent"),
    )
    def script_cycleEmoji(self, gesture):
        current = _cfgGet("emoji", "off")
        if current not in _EMOJI_VALUES:
            current = "off"
        new = _EMOJI_VALUES[(_EMOJI_VALUES.index(current) + 1) % len(_EMOJI_VALUES)]
        _cfgSet("emoji", new)
        _espeak_faus.applyFaEnvironment()
        ui.message(_EMOJI_MESSAGES[new])

    def terminate(self):
        super().terminate()
