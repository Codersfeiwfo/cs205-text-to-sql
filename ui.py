"""Golden Climate styling: cream backdrop, gold accents, translucent smoked-glass cards."""
import html

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600;700&family=Open+Sans:wght@400;600;700;800&display=swap');
:root{--navy:#0e1a30;--gold:#e8b13c;--gold-d:#b9800f;--ink:#1b2438;--line:rgba(185,128,15,.28);}
html,body,.stApp,[data-testid="stSidebar"]{font-family:'Open Sans',system-ui,sans-serif;}
.stApp{background:radial-gradient(1100px 480px at 88% -8%,rgba(232,177,60,.22),transparent 60%),linear-gradient(180deg,#fdf9f0 0%,#fbeecb 100%);background-attachment:fixed;}
[data-testid="stHeader"]{background:transparent;}
.block-container{max-width:1200px;padding-top:2.2rem;padding-bottom:4rem;}

/* hero — smoked translucent glass (not solid navy) */
.gc-hero{
  position:relative;
  overflow:hidden;
  border-radius:26px;
  padding:2.4rem 2.8rem;
  background:radial-gradient(700px 300px at 92% 0%,rgba(232,177,60,.24),transparent 60%),linear-gradient(135deg,rgba(16,28,54,.64) 0%,rgba(28,48,86,.52) 100%);
  backdrop-filter:blur(18px);
  -webkit-backdrop-filter:blur(18px);
  border:1px solid rgba(255,255,255,.22);
  box-shadow:0 16px 42px rgba(14,26,48,.16);
}
.gc-hero::before{content:"";position:absolute;inset:0;background-image:radial-gradient(rgba(232,177,60,.75) 1.3px,transparent 1.8px);background-size:38px 38px;opacity:.22;-webkit-mask-image:linear-gradient(110deg,transparent 35%,#000 100%);mask-image:linear-gradient(110deg,transparent 35%,#000 100%);}
.gc-hero>*{position:relative;}
.gc-eyebrow{display:inline-block;font-size:.7rem;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:var(--gold);border:1px solid rgba(232,177,60,.5);border-radius:999px;padding:.35rem .9rem;background:rgba(14,26,48,.28);}
.gc-title{font-size:clamp(1.9rem,4.4vw,3.1rem);font-weight:800;line-height:1.08;letter-spacing:.015em;text-transform:uppercase;color:#fff;margin:1rem 0 .6rem;text-shadow:0 2px 10px rgba(10,18,36,.25);}
.gc-title span{color:var(--gold);}
.gc-sub{color:#f4ecd6;font-size:1.02rem;max-width:46rem;line-height:1.55;margin:0;}

/* headings */
.gc-kicker{font-size:.72rem;font-weight:800;letter-spacing:.2em;text-transform:uppercase;color:var(--gold-d);margin-top:.4rem;}
.gc-h{font-family:'Cormorant Garamond',Georgia,serif;font-size:1.9rem;font-weight:700;color:var(--navy);line-height:1.15;margin:.1rem 0 .5rem;}
.gc-lead{color:#3c465c;font-size:1rem;line-height:1.55;margin:0 0 1rem;}

/* KPI cards — smoked translucent glass */
.gc-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(var(--kpi-min,210px),1fr));gap:16px;margin:1.1rem 0 1.4rem;}
.gc-kpi{
  display:flex;
  gap:14px;
  align-items:center;
  padding:1.05rem 1.2rem;
  border-radius:18px;
  background:linear-gradient(160deg,rgba(18,31,58,.62),rgba(14,24,46,.52));
  backdrop-filter:blur(16px);
  -webkit-backdrop-filter:blur(16px);
  border:1px solid rgba(232,177,60,.3);
  box-shadow:0 8px 24px rgba(14,26,48,.12);
  transition:transform .15s,border-color .15s,background .15s;
}
.gc-kpi:hover{transform:translateY(-2px);border-color:rgba(232,177,60,.75);background:linear-gradient(160deg,rgba(18,31,58,.74),rgba(14,24,46,.64));}
.gc-ico{flex:0 0 34px;width:34px;height:34px;fill:none;stroke:var(--gold);stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;}
.gc-kpi-l{font-size:.66rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--gold);}
.gc-kpi-v{font-size:1.55rem;font-weight:800;color:#fff;line-height:1.15;}
.gc-kpi-s{font-size:.74rem;color:#dce3f2;margin-top:.1rem;}
.gc-kpi.accent{background:linear-gradient(135deg,rgba(246,205,104,.9),rgba(227,168,46,.88));border-color:rgba(255,255,255,.35);}
.gc-kpi.accent .gc-ico{stroke:#0e1a30;}
.gc-kpi.accent .gc-kpi-l{color:#5a3d00;}
.gc-kpi.accent .gc-kpi-v{color:#0e1a30;}
.gc-kpi.accent .gc-kpi-s{color:#5a3d00;}

/* cards */
.gc-answer{border-radius:18px;padding:1.1rem 1.3rem;background:rgba(255,253,246,.82);backdrop-filter:blur(12px);border:1px solid var(--line);border-left:5px solid var(--gold);box-shadow:0 8px 22px rgba(185,128,15,.10);margin-bottom:1rem;}
.gc-answer .gc-kpi-l{color:var(--gold-d);}
.gc-answer p{margin:.3rem 0 0;color:var(--ink);font-size:1.02rem;line-height:1.55;}
.gc-empty{border-radius:20px;padding:2rem 1.6rem;border:1.5px dashed rgba(185,128,15,.45);background:rgba(255,253,246,.6);color:#5a4a1f;text-align:center;}

/* verdict and ranking — smoked translucent glass */
.gc-verdict{
  border-radius:22px;
  padding:1.5rem 1.7rem;
  background:linear-gradient(150deg,rgba(18,31,58,.66),rgba(14,24,46,.56));
  backdrop-filter:blur(18px);
  -webkit-backdrop-filter:blur(18px);
  border:1px solid rgba(232,177,60,.32);
  box-shadow:0 12px 30px rgba(14,26,48,.14);
  margin-bottom:1rem;
}
.gc-v-word{font-size:2rem;font-weight:800;text-transform:uppercase;letter-spacing:.03em;line-height:1.1;margin:.35rem 0 .45rem;}
.gc-v-text{color:#e6ecf7;font-size:.98rem;line-height:1.55;margin:0;}
.gc-gauge{position:relative;height:10px;border-radius:99px;background:linear-gradient(90deg,#2fbf7a 0%,#e8b13c 55%,#ff6b5e 100%);margin:1.5rem 0 .5rem;}
.gc-gauge i{position:absolute;top:-5px;width:4px;height:20px;border-radius:3px;background:#fff;box-shadow:0 0 0 3px rgba(255,255,255,.3);transform:translateX(-50%);}
.gc-gauge-l{display:flex;justify-content:space-between;font-size:.68rem;letter-spacing:.1em;text-transform:uppercase;color:#cdd7eb;}

.gc-rank{
  border-radius:20px;
  padding:1.2rem 1.3rem;
  background:linear-gradient(160deg,rgba(18,31,58,.62),rgba(14,24,46,.52));
  backdrop-filter:blur(16px);
  -webkit-backdrop-filter:blur(16px);
  border:1px solid rgba(232,177,60,.3);
  box-shadow:0 8px 24px rgba(14,26,48,.12);
}
.gc-rank-t{font-family:'Cormorant Garamond',Georgia,serif;font-size:1.5rem;font-weight:700;color:#fff;margin:0 0 .6rem;}
.gc-rank-row{display:grid;grid-template-columns:1.6rem 1fr auto;gap:.25rem .7rem;align-items:center;padding:.5rem 0;border-top:1px solid rgba(255,255,255,.12);}
.gc-rn{color:var(--gold);font-weight:800;}
.gc-rname{color:#f7f1e1;font-weight:600;font-size:.92rem;}
.gc-rname small{color:#cfd9ec;font-weight:400;margin-left:.4rem;}
.gc-rval{color:#fff;font-weight:800;}
.gc-bar{grid-column:2 / 4;height:5px;border-radius:4px;background:rgba(255,255,255,.14);}
.gc-bar i{display:block;height:100%;border-radius:4px;background:linear-gradient(90deg,#c98a12,#f3c55a);}
.gc-foot{margin-top:2.2rem;text-align:center;font-size:.78rem;letter-spacing:.06em;color:#8a6a20;}

/* tabs */
[role="tablist"]{gap:6px;border-bottom:1px solid var(--line);}
.stTabs [data-baseweb="tab-list"]{gap:6px;border-bottom:1px solid var(--line);}
[data-testid="stTab"],.stTabs [data-baseweb="tab"]{height:3rem;padding:0 1.1rem;}
[data-testid="stTab"] p,.stTabs [data-baseweb="tab"] p{text-transform:uppercase!important;letter-spacing:.09em!important;font-weight:700!important;font-size:.82rem!important;color:var(--ink);}
[data-testid="stTab"][aria-selected="true"] p,.stTabs [aria-selected="true"] p{color:var(--gold-d)!important;}
.react-aria-SelectionIndicator,.stTabs [data-baseweb="tab-highlight"]{background-color:var(--gold)!important;height:3px;}

/* buttons */
button[data-testid^="stBaseButton-primary"]{background:linear-gradient(135deg,#f6cd68,#e3a82e);color:#0e1a30;border:none;border-radius:999px;padding:.55rem 1.7rem;font-weight:800;letter-spacing:.07em;text-transform:uppercase;box-shadow:0 8px 20px rgba(227,168,46,.38);transition:transform .15s,box-shadow .15s;}
button[data-testid^="stBaseButton-primary"]:hover{transform:translateY(-1px);box-shadow:0 12px 26px rgba(227,168,46,.5);color:#0e1a30;}
button[data-testid^="stBaseButton-primary"] p{font-weight:800;}
button[data-testid^="stBaseButton-secondary"]{background:rgba(255,253,246,.8);color:#6b4a0a;border:1.5px solid rgba(185,128,15,.55);border-radius:999px;font-weight:700;transition:background .15s;}
button[data-testid^="stBaseButton-secondary"]:hover{background:#fbe6ae;border-color:var(--gold-d);color:#4a3200;}

/* inputs, forms, containers */
[data-baseweb="input"],[data-baseweb="select"]>div,[data-baseweb="base-input"]{border-radius:12px;}
[data-testid="stForm"]{border:1px solid var(--line);border-radius:20px;background:rgba(255,253,246,.7);padding:1.2rem 1.3rem;}
[data-testid="stExpander"]{border:1px solid var(--line);border-radius:14px;background:rgba(255,253,246,.6);}
[data-testid="stPlotlyChart"]{background:rgba(255,253,246,.75);border:1px solid var(--line);border-radius:18px;padding:.5rem;overflow:hidden;}
[data-testid="stAlert"]{border-radius:14px;}
[data-testid="stDataFrame"]{border-radius:14px;overflow:hidden;border:1px solid var(--line);}

/* background images (static/bg_main.jpg, static/bg_side.jpg) */
.stApp{isolation:isolate;}
.stApp::before{content:"";position:fixed;inset:-40px;z-index:-2;background:url("app/static/bg_main.jpg") center 34%/cover no-repeat;filter:blur(13px) saturate(1.15);}
.stApp::after{content:"";position:fixed;inset:0;z-index:-1;background:linear-gradient(180deg,rgba(253,249,240,.46) 0%,rgba(252,243,219,.78) 38%,rgba(251,238,203,.90) 100%);}

/* sidebar — keep original dark style */
[data-testid="stSidebar"]{position:relative;overflow:hidden;background:#0e1a30;border-right:1px solid rgba(232,177,60,.25);}
[data-testid="stSidebar"]::before{content:"";position:absolute;inset:-24px;z-index:0;background:url("app/static/bg_side.jpg") center/cover no-repeat;filter:blur(8px) saturate(1.1);}
[data-testid="stSidebar"]::after{content:"";position:absolute;inset:0;z-index:0;background:linear-gradient(180deg,rgba(10,18,36,.62) 0%,rgba(10,18,36,.84) 55%,rgba(10,18,36,.93) 100%);}
[data-testid="stSidebar"]>div,[data-testid="stSidebarContent"]{position:relative;z-index:1;background:transparent!important;}
.gc-side-title{font-size:.76rem;font-weight:800;letter-spacing:.18em;text-transform:uppercase;color:var(--gold);margin:.5rem 0 .7rem;}
.gc-side-card{border-radius:14px;padding:.9rem 1rem;background:rgba(232,177,60,.10);border:1px solid rgba(232,177,60,.3);color:#f6ecd3;font-size:.86rem;line-height:1.5;}
.gc-side-text{color:#b9c2d6;font-size:.82rem;line-height:1.55;}
.gc-side-text code{color:var(--gold);background:rgba(232,177,60,.12);padding:.05rem .3rem;border-radius:5px;}
</style>
"""

ICONS = {
    "building": '<path d="M4 21V5l8-3 8 3v16M9 21v-4h6v4M8 8h2M14 8h2M8 12h2M14 12h2"/>',
    "pin": '<path d="M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    "dollar": '<circle cx="12" cy="12" r="9"/><path d="M14.5 9.2c-.4-1-1.4-1.5-2.6-1.5-1.5 0-2.6.8-2.6 2s1 1.7 2.7 2.1c1.7.4 2.6.9 2.6 2.1 0 1.2-1.1 2-2.7 2-1.3 0-2.3-.6-2.7-1.6M12 6v1.7M12 16.3V18"/>',
    "wallet": '<path d="M3 7h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7zM3 7l12-4v4M16 14h2"/>',
    "scale": '<path d="M12 3v18M6 21h12M5 7h14M5 7l-3 7a3 3 0 0 0 6 0L5 7zM19 7l-3 7a3 3 0 0 0 6 0l-3-7z"/>',
}
TONE_ON_DARK = {"good": "#4cd08f", "ok": "#7cc4ff", "warn": "#f6b042", "bad": "#ff7a6b"}


def _flat(s: str) -> str:
    """Joins HTML into one line: blank lines and indentation are treated as code blocks by Markdown."""
    return "".join(line.strip() for line in s.splitlines())


def md(markup: str) -> None:
    st.markdown(_flat(markup), unsafe_allow_html=True)


def inject_css() -> None:
    st.markdown(_flat(CSS.replace("}\n", "}")), unsafe_allow_html=True)


def icon(name: str) -> str:
    return f'<svg class="gc-ico" viewBox="0 0 24 24">{ICONS[name]}</svg>'


def hero(badge: str, title: str, subtitle: str) -> None:
    md(f'<div class="gc-hero"><span class="gc-eyebrow">{html.escape(badge)}</span>'
       f'<div class="gc-title">{title}</div><p class="gc-sub">{html.escape(subtitle)}</p></div>')


def heading(kicker: str, title: str, lead: str = "") -> None:
    lead_html = f'<p class="gc-lead">{html.escape(lead)}</p>' if lead else ""
    md(f'<div class="gc-kicker">&#10022; {html.escape(kicker)}</div><div class="gc-h">{html.escape(title)}</div>{lead_html}')


def kpi_cards(items: list, min_width: int = 210) -> None:
    """items: dict(icon, label, value, sub=None, accent=False); min_width: min card width in px"""
    cards = "".join(
        f'<div class="gc-kpi{" accent" if it.get("accent") else ""}">{icon(it["icon"])}'
        f'<div><div class="gc-kpi-l">{html.escape(it["label"])}</div>'
        f'<div class="gc-kpi-v">{html.escape(it["value"])}</div>'
        + (f'<div class="gc-kpi-s">{html.escape(it["sub"])}</div>' if it.get("sub") else "") + "</div></div>"
        for it in items)
    md(f'<div class="gc-kpis" style="--kpi-min:{min_width}px">{cards}</div>')


def answer_card(text: str) -> None:
    md(f'<div class="gc-answer"><div class="gc-kpi-l">Agent Answer</div><p>{html.escape(text)}</p></div>')


def empty_card(text: str) -> None:
    md(f'<div class="gc-empty">{html.escape(text)}</div>')


def verdict_card(res) -> None:
    color = TONE_ON_DARK[res.tone]
    direction = "above" if res.deviation_pct >= 0 else "below"
    pos = min(max(res.percentile, 2), 98)
    md(f'<div class="gc-verdict"><div class="gc-kpi-l">Price Verdict</div>'
       f'<div class="gc-v-word" style="color:{color}">{html.escape(res.verdict)}</div>'
       f'<p class="gc-v-text">Your price is {abs(res.deviation_pct):.0f}% {direction} the comparables median. '
       f'{res.percentile:.0f}% of similar listings are priced lower.</p>'
       f'<div class="gc-gauge"><i style="left:{pos:.0f}%"></i></div>'
       f'<div class="gc-gauge-l"><span>below market</span><span>above market</span></div></div>')


def ranking_card(title: str, rows: list, max_value: float) -> None:
    """rows: (district, value, listings_count)"""
    body = "".join(
        f'<div class="gc-rank-row"><span class="gc-rn">{i}</span>'
        f'<span class="gc-rname">{html.escape(str(name))}<small>{int(n)} listings</small></span>'
        f'<span class="gc-rval">${value:,.0f}</span>'
        f'<div class="gc-bar"><i style="width:{100 * value / max_value:.0f}%"></i></div></div>'
        for i, (name, value, n) in enumerate(rows, 1))
    md(f'<div class="gc-rank"><div class="gc-rank-t">{html.escape(title)}</div>{body}</div>')