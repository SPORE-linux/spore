#!/usr/bin/env python3
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk
BASE_CSS = """
window.spore-root {
    background-color: #0b0d12;
    color: #ffffff;
    font-family: "Inter", "IBM Plex Sans", sans-serif;
}
.hero-title { font-size: 64px; font-weight: 700; letter-spacing: -1.4px; color: #ffffff; text-shadow: none; }
.hero-tagline { font-size: 20px; font-weight: 400; color: rgba(255, 255, 255, 0.90); text-shadow: none; }
.hero-section { font-size: 21px; font-weight: 600; color: #ffffff; text-shadow: none; }
.hero-body { font-size: 16px; color: rgba(255, 255, 255, 0.78); text-shadow: none; }
.space-hint { font-size: 13px; letter-spacing: 1.4px; color: rgba(255, 255, 255, 0.65); text-shadow: none; }
.nav-island { background-color: rgba(18, 22, 28, 0.58); border-radius: 999px; border: 1px solid rgba(255, 255, 255, 0.12); border-top: 1px solid rgba(255, 255, 255, 0.22); box-shadow: none; padding: 4px; }
.island-tab { font-size: 13px; font-weight: 500; color: rgba(255, 255, 255, 0.60); padding: 6px 15px; border-radius: 999px; }
.island-tab-active { font-size: 13px; font-weight: 600; color: #ffffff; padding: 6px 15px; border-radius: 999px; }
.edge-btn { background: transparent; background-image: none; border: none; box-shadow: none; color: rgba(255, 255, 255, 0.58); font-size: 26px; padding: 14px; border-radius: 999px; }
.edge-btn:hover { background-color: rgba(255, 255, 255, 0.10); color: #ffffff; }
.edge-btn:disabled { color: rgba(255, 255, 255, 0.12); }
.step-eyebrow { font-size: 12px; font-weight: 600; letter-spacing: 1.4px; color: #86DF63; text-shadow: none; }
.step-title { font-size: 40px; font-weight: 700; letter-spacing: -0.9px; color: #ffffff; text-shadow: none; }
.step-desc { font-size: 15.5px; color: rgba(255, 255, 255, 0.78); text-shadow: none; }
.opt-card { background-color: rgba(18, 22, 28, 0.46); border: 1px solid rgba(255, 255, 255, 0.10); border-top: 1px solid rgba(255, 255, 255, 0.20); border-radius: 14px; padding: 15px 19px; }
.opt-card:hover { background-color: rgba(255, 255, 255, 0.09); border-color: rgba(255, 255, 255, 0.18); }
.opt-card-active { background-color: rgba(134, 223, 99, 0.14); border: 1px solid rgba(134, 223, 99, 0.55); border-top: 1px solid rgba(185, 245, 160, 0.70); border-radius: 14px; padding: 15px 19px; }
.icon-window { background-color: rgba(18, 22, 28, 0.45); border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 12px; }
.chip-btn, .chip-btn-active, .btn-subtle { background-image: none; box-shadow: none; color: #ffffff; font-family: "Inter", "IBM Plex Sans", sans-serif; }
.chip-btn { background-color: rgba(18, 22, 28, 0.46); border: 1px solid rgba(255, 255, 255, 0.10); border-top: 1px solid rgba(255, 255, 255, 0.20); border-radius: 11px; padding: 10px 16px; font-size: 13.5px; font-weight: 500; }
.chip-btn:hover { background-color: rgba(255, 255, 255, 0.10); }
.chip-btn-active { background-color: rgba(134, 223, 99, 0.16); border: 1px solid rgba(134, 223, 99, 0.55); border-radius: 11px; padding: 10px 16px; font-size: 13.5px; font-weight: 600; }
.btn-lime {
    background-image: none;
    background-color: #86DF63;
    box-shadow: none;
    color: #0b130b;
    border: 1px solid rgba(210, 255, 190, 0.65);
    border-radius: 999px;
    padding: 13px 28px;
    font-size: 14.5px;
    font-weight: 700;
    text-shadow: none;
    font-family: "Inter", "IBM Plex Sans", sans-serif;
}
.btn-lime:hover { background-color: #96EB74; box-shadow: none; }
.btn-lime:active { background-color: #74CC52; }
.btn-lime:disabled {
    opacity: 1.0;
    background-color: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.10);
    color: rgba(255, 255, 255, 0.28);
    box-shadow: none;
}
.btn-subtle { background-color: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.14); border-top: 1px solid rgba(255, 255, 255, 0.24); border-radius: 999px; padding: 12px 24px; font-size: 14px; font-weight: 500; }
.btn-subtle:hover { background-color: rgba(255, 255, 255, 0.14); }
.profile-shell {
    background-color: rgba(18, 22, 28, 0.48);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-top: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 20px;
    padding: 24px;
    box-shadow: none;
}
.profile-header-sep { padding-bottom: 12px; border-bottom: 1px solid rgba(255, 255, 255, 0.08); }
.device-pill { background-color: rgba(134, 223, 99, 0.12); border: 1px solid rgba(134, 223, 99, 0.30); border-radius: 999px; padding: 4px 12px; font-size: 11px; font-weight: 600; letter-spacing: 0.8px; color: #b7f59e; }
entry.spore-input, entry.spore-input-err { background-color: rgba(255, 255, 255, 0.06); background-image: none; color: #ffffff; border-radius: 12px; min-height: 44px; padding: 0 14px; font-size: 14px; box-shadow: none; }
entry.spore-input { border: 1px solid rgba(255, 255, 255, 0.12); border-top: 1px solid rgba(255, 255, 255, 0.20); }
entry.spore-input:focus { background-color: rgba(255, 255, 255, 0.11); border: 1px solid rgba(134, 223, 99, 0.65); }
entry.spore-input-err { background-color: rgba(255, 105, 97, 0.10); border: 1px solid #ff6961; }
"""
_ACCENT_PROVIDER = None
def set_accent_hex(hex_color: str = "#86DF63"):
    global _ACCENT_PROVIDER
    screen = Gdk.Screen.get_default()
    if _ACCENT_PROVIDER is not None:
        Gtk.StyleContext.remove_provider_for_screen(screen, _ACCENT_PROVIDER)
    _ACCENT_PROVIDER = Gtk.CssProvider()
    _ACCENT_PROVIDER.load_from_data(f"@define-color accent_color {hex_color};".encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(screen, _ACCENT_PROVIDER, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
def apply_theme():
    set_accent_hex("#86DF63")
    provider = Gtk.CssProvider()
    provider.load_from_data(BASE_CSS.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
def apply_profile_theme(): pass
def apply_icon_win_theme(): pass
def apply_scale_theme(): pass
def apply_nav_island_theme(): pass
SUMMARY_CSS = """
.summary-tile { background-color: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.10); border-top: 1px solid rgba(255, 255, 255, 0.18); border-radius: 14px; padding: 11px 14px; }
.modal-scrim { background-color: rgba(8, 10, 14, 0.68); }
.modal-sheet { background-color: rgba(22, 26, 35, 0.92); border: 1px solid rgba(255, 255, 255, 0.14); border-top: 1px solid rgba(255, 255, 255, 0.26); border-radius: 20px; padding: 26px 28px; box-shadow: none; }
"""
def apply_summary_theme():
    provider = Gtk.CssProvider()
    provider.load_from_data(SUMMARY_CSS.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 3)
INSTALL_VIEW_CSS = """
.confirm-card { background-color: rgba(18, 22, 28, 0.58); border: 1px solid rgba(255, 255, 255, 0.14); border-top: 1px solid rgba(255, 255, 255, 0.26); border-radius: 22px; padding: 28px 30px; box-shadow: none; }
.feature-card { background-color: rgba(18, 22, 28, 0.46); border: 1px solid rgba(255, 255, 255, 0.12); border-top: 1px solid rgba(255, 255, 255, 0.22); border-radius: 20px; padding: 24px; }
.inst-heading { font-size: 26px; font-weight: 700; letter-spacing: -0.5px; color: #ffffff; }
.inst-pct { font-size: 24px; font-weight: 700; color: #86DF63; }
"""
def apply_install_view_theme():
    provider = Gtk.CssProvider()
    provider.load_from_data(INSTALL_VIEW_CSS.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 4)
def _apply_flat_install_css():
    css = b"""
    .install-card-flat { background-color: rgba(16, 20, 27, 0.72); border-radius: 18px; border: 1px solid rgba(255, 255, 255, 0.10); box-shadow: none; padding: 0px; }
    .details-link-btn { background: transparent; border: none; box-shadow: none; padding: 2px 0px; color: rgba(255, 255, 255, 0.62); font-size: 12px; }
    .details-link-btn:hover { color: #ffffff; }
    """
    prov = Gtk.CssProvider()
    prov.load_from_data(css)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 10)
_apply_flat_install_css()
