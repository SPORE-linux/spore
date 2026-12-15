from pathlib import Path

OUT = Path("/opt/spore/welcome")

def render_svg(dark: bool) -> str:
    sky1, sky2 = ("#1a2433", "#2b3a4e") if dark else ("#7aa2d4", "#bfd6f0")
    mtn1, mtn2 = ("#1c2630", "#131b22") if dark else ("#4a6482", "#31465e")
    bar = "rgba(18,21,26,0.90)" if dark else "rgba(242,245,250,0.92)"
    win = "#181a1e" if dark else "#ffffff"
    win2 = "#22252b" if dark else "#eef1f6"
    bdr = "#323743" if dark else "#cbd5e1"
    txt = "#cbd5e1" if dark else "#334155"
    acc = "#64748b" if dark else "#3b82f6"
    return f'''<svg xmlns="http://w3.org" width="260" height="150" viewBox="0 0 260 150">
  <defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="{sky1}"/><stop offset="100%" stop-color="{sky2}"/></linearGradient></defs>
  <rect width="260" height="150" rx="10" fill="url(#sky)"/>
  <polygon points="0,108 68,68 148,104 205,74 260,96 260,150 0,150" fill="{mtn1}"/>
  <polygon points="0,122 52,92 125,118 190,94 260,115 260,150 0,150" fill="{mtn2}"/>
  <!-- Верхняя панель -->
  <rect x="0" y="0" width="260" height="11" fill="{bar}"/>
  <circle cx="8" cy="5.5" r="2.8" fill="{acc}"/><rect x="14" y="3.5" width="6" height="4" rx="1.5" fill="{txt}" opacity="0.7"/>
  <rect x="23" y="3.5" width="6" height="4" rx="1.5" fill="{txt}" opacity="0.7"/>
  <rect x="112" y="2.5" width="36" height="6" rx="3" fill="{win2}"/>
  <rect x="218" y="2.5" width="36" height="6" rx="3" fill="{win2}"/>
  <!-- Меню Пуск слева -->
  <rect x="6" y="15" width="76" height="72" rx="6" fill="{win}" stroke="{bdr}" stroke-width="0.8"/>
  <rect x="10" y="19" width="68" height="7" rx="3" fill="{win2}"/>
  <rect x="10" y="30" width="16" height="14" rx="3" fill="{win2}"/><rect x="29" y="30" width="16" height="14" rx="3" fill="{win2}"/>
  <rect x="10" y="47" width="16" height="14" rx="3" fill="{win2}"/><rect x="29" y="47" width="16" height="14" rx="3" fill="{win2}"/>
  <rect x="50" y="31" width="26" height="3" rx="1.5" fill="{txt}" opacity="0.6"/><rect x="50" y="38" width="22" height="3" rx="1.5" fill="{txt}" opacity="0.5"/>
  <rect x="50" y="45" width="25" height="3" rx="1.5" fill="{txt}" opacity="0.5"/><rect x="50" y="52" width="20" height="3" rx="1.5" fill="{txt}" opacity="0.5"/>
  <rect x="10" y="75" width="68" height="8" rx="3" fill="{win2}"/>
  <!-- Ярлыки рабочего стола -->
  <rect x="10" y="102" width="12" height="10" rx="2" fill="#eab308"/><rect x="9" y="114" width="14" height="2.5" rx="1" fill="#f8fafc" opacity="0.85"/>
  <rect x="10" y="123" width="12" height="11" rx="2" fill="#94a3b8"/><rect x="9" y="136" width="14" height="2.5" rx="1" fill="#f8fafc" opacity="0.85"/>
  <!-- Окно Терминала справа сверху -->
  <rect x="132" y="15" width="122" height="62" rx="5" fill="#121417" stroke="{bdr}" stroke-width="0.8"/>
  <circle cx="152" cy="36" r="10" fill="none" stroke="#94a3b8" stroke-width="3.5"/>
  <circle cx="163" cy="46" r="5" fill="none" stroke="#a3e635" stroke-width="2.5"/>
  <rect x="176" y="25" width="38" height="3" rx="1.5" fill="#a3e635"/><rect x="176" y="31" width="62" height="2.5" rx="1" fill="#94a3b8"/>
  <rect x="176" y="36" width="54" height="2.5" rx="1" fill="#94a3b8"/><rect x="176" y="41" width="66" height="2.5" rx="1" fill="#94a3b8"/>
  <rect x="176" y="48" width="44" height="4" rx="1.5" fill="{acc}"/>
  <!-- Окно Thunar справа снизу -->
  <rect x="152" y="82" width="102" height="62" rx="5" fill="{win}" stroke="{bdr}" stroke-width="0.8"/>
  <rect x="152" y="82" width="102" height="10" rx="5" fill="{win2}"/>
  <rect x="156" y="96" width="22" height="44" rx="3" fill="{win2}"/>
  <rect x="182" y="97" width="19" height="20" rx="3" fill="{acc}" opacity="0.35" stroke="{acc}" stroke-width="0.8"/>
  <rect x="205" y="97" width="19" height="20" rx="3" fill="{win2}"/><rect x="228" y="97" width="19" height="20" rx="3" fill="{win2}"/>
  <rect x="182" y="121" width="19" height="20" rx="3" fill="{win2}"/>
</svg>'''

(OUT / "preview_dark.svg").write_text(render_svg(True), "utf-8")
(OUT / "preview_light.svg").write_text(render_svg(False), "utf-8")
