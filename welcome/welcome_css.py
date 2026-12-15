def build_css(accent: str) -> bytes:
    return f"""
window {{ background-color: #0b0d10; color: #f1f5f9; }}
.graphite-card {{ background-color: rgba(22, 25, 31, 0.94); border: 1px solid rgba(255, 255, 255, 0.09); border-top-color: rgba(255, 255, 255, 0.16); border-radius: 18px; padding: 36px 42px; }}
.title {{ font-size: 22px; font-weight: 600; color: #f8fafc; letter-spacing: 0.1px; }}
.sub {{ font-size: 14px; color: #94a3b8; }}
.card-h {{ font-size: 15px; font-weight: 600; color: #f1f5f9; }}
.card-p {{ font-size: 12.5px; color: #8b95a5; }}
.dd-box {{ background-color: #161920; border: 1px solid rgba(255, 255, 255, 0.12); border-top-color: rgba(255, 255, 255, 0.20); border-radius: 12px; padding: 4px; }}
button.dd-head, button.dd-head:hover, button.dd-head:active {{ background: transparent; background-image: none; box-shadow: none; text-shadow: none; border: none; padding: 10px 20px; min-width: 280px; font-size: 15px; font-weight: 500; color: #f1f5f9; }}
.dd-sep {{ background-color: rgba(255, 255, 255, 0.08); min-height: 1px; margin: 2px 10px; }}
button.lang-item, button.lang-item:active {{ background: transparent; background-image: none; box-shadow: none; text-shadow: none; border: none; border-radius: 8px; padding: 9px 16px; margin: 2px 4px; color: #94a3b8; font-size: 14.5px; font-weight: 500; transition: all 160ms ease; }}
button.lang-item:hover {{ background-color: rgba(255, 255, 255, 0.07); color: #f8fafc; }}
button.cont-btn, button.cont-btn:active {{ background-color: #f1f5f9; background-image: none; box-shadow: none; text-shadow: none; color: #0b0d10; font-weight: 600; letter-spacing: 0.2px; border-radius: 12px; padding: 11px 24px; min-width: 288px; font-size: 15px; border: none; transition: all 180ms ease; }}
button.cont-btn:hover {{ background-color: #ffffff; }}
button.choice-card {{ background-color: #161920; background-image: none; box-shadow: none; text-shadow: none; border: 1px solid rgba(255, 255, 255, 0.11); border-top-color: rgba(255, 255, 255, 0.18); border-radius: 12px; padding: 12px 22px; font-size: 15.5px; font-weight: 500; color: #e2e8f0; transition: all 180ms ease; }}
button.choice-card:hover {{ border-color: rgba(255, 255, 255, 0.26); background-color: #1c2029; color: #ffffff; }}
button.choice-card.active {{ border: 1px solid #9ad936; background-color: rgba(154, 217, 54, 0.10); color: #f8fafc; font-weight: 600; }}
button.wall-card {{ background: #181c23; box-shadow: none; border: 2px solid #262c36; border-radius: 10px; padding: 3px; }}
button.wall-card.active {{ border-color: #e2e8f0; }}
button.primary, button.primary:active {{ background-color: #f1f5f9; background-image: none; box-shadow: none; text-shadow: none; color: #0b0d10; font-weight: 600; border-radius: 11px; padding: 10px 26px; font-size: 14px; border: none; transition: all 160ms ease; }}
button.primary:hover {{ background-color: #ffffff; }}
button.ghost {{ background: transparent; box-shadow: none; color: #94a3b8; border-radius: 11px; padding: 10px 18px; border: 1px solid rgba(255, 255, 255, 0.10); transition: all 160ms ease; }}
button.ghost:hover {{ background: rgba(255, 255, 255, 0.05); color: #f1f5f9; }}
.dot {{ background: rgba(255, 255, 255, 0.16); border-radius: 4px; min-width: 7px; min-height: 7px; transition: all 200ms ease; }}
.dot.active {{ background: #f1f5f9; min-width: 24px; }}
.pseudo-bar {{ background-color: rgba(15, 18, 23, 0.92); box-shadow: none; border: 1px solid rgba(255, 255, 255, 0.10); border-radius: 11px; padding: 3px 6px; }}
.bar-pill {{ background-color: rgba(255, 255, 255, 0.06); border-radius: 7px; padding: 3px 12px; font-size: 12px; font-weight: 500; color: #e2e8f0; }}
.bar-accent-pill {{ background-color: #f1f5f9; border-radius: 7px; padding: 3px 12px; font-size: 12px; font-weight: 700; color: #0b0d10; }}
.bar-hint {{ background-color: rgba(15, 18, 23, 0.90); box-shadow: none; border: 1px solid rgba(255, 255, 255, 0.09); border-radius: 9px; padding: 4px 14px; font-size: 12px; color: #94a3b8; }}
""".encode()
