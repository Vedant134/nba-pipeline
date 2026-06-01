"""
NBA Driving Efficiency Dashboard
Queries BigQuery and generates a self-contained HTML report.
Run: python dashboard.py
"""

import os
import json
import webbrowser
from dotenv import load_dotenv
from google.cloud import bigquery
import pandas as pd

load_dotenv()

PROJECT_ID = os.environ["GCP_PROJECT_ID"]
TABLE = f"{PROJECT_ID}.nba_marts.mart_pg_lineup_efficiency"
TABLE_FALLBACK = f"{PROJECT_ID}.nba_staging_nba_marts.mart_pg_lineup_efficiency"


def fetch_data() -> pd.DataFrame:
    client = bigquery.Client(project=PROJECT_ID)
    for table in [TABLE, TABLE_FALLBACK]:
        try:
            df = client.query(
                f"SELECT * FROM `{table}` ORDER BY drives_per_game DESC"
            ).to_dataframe(create_bqstorage_client=False)
            print(f"[dashboard] {len(df)} rows from {table}")
            return df
        except Exception as e:
            print(f"[dashboard] {table}: {e}")
            continue
    raise RuntimeError("mart_pg_lineup_efficiency not found. Run dbt first.")


def build_dashboard(df: pd.DataFrame) -> str:
    # ── color tokens ─────────────────────────────────────────────────────────
    C_SHOOT   = "#3b82f6"
    C_NOSHOOT = "#f97316"
    C_BG      = "#080c14"
    C_CARD    = "#0f1623"
    C_BORDER  = "#1e2d45"
    C_TEXT    = "#e2e8f0"
    C_MUTED   = "#64748b"
    C_GRID    = "#1a2535"
    C_GREEN   = "#10b981"
    C_PURPLE  = "#8b5cf6"

    def j(obj): return json.dumps(obj)

    # ── derive one-row-per-PG primary lineup (highest minutes) ───────────────
    primary = (
        df.sort_values("lineup_win_pct", ascending=False)
          .groupby("player_name", as_index=False)
          .first()
    )
    primary = primary.sort_values("drives_per_game", ascending=False).head(20)

    # ── PGs with BOTH big types (for win% comparison) ────────────────────────
    both_df = df.groupby("player_name").filter(
        lambda g: g["big_type"].nunique() == 2
    )
    shoot_w    = both_df[both_df["big_type"] == "shooting_big"].set_index("player_name")
    noshoot_w  = both_df[both_df["big_type"] == "non_shooting_big"].set_index("player_name")
    common_pgs = sorted(
        shoot_w.index.intersection(noshoot_w.index),
        key=lambda p: shoot_w.loc[p, "drives_per_game"],
        reverse=True
    )[:12]

    # ── KPI values ────────────────────────────────────────────────────────────
    shoot_primary   = primary[primary["big_type"] == "shooting_big"]
    noshoot_primary = primary[primary["big_type"] == "non_shooting_big"]

    avg_fg_shoot   = shoot_primary["drive_fg_pct"].mean()   if len(shoot_primary)   else 0
    avg_fg_noshoot = noshoot_primary["drive_fg_pct"].mean() if len(noshoot_primary) else 0
    delta_fg       = avg_fg_shoot - avg_fg_noshoot
    n_shoot        = len(shoot_primary)
    n_noshoot      = len(noshoot_primary)

    avg_winpct_shoot   = shoot_w.loc[common_pgs,   "lineup_win_pct"].mean() if common_pgs else 0
    avg_winpct_noshoot = noshoot_w.loc[common_pgs, "lineup_win_pct"].mean() if common_pgs else 0
    delta_win = avg_winpct_shoot - avg_winpct_noshoot

    # ─────────────────────────────────────────────────────────────────────────
    # Chart 1: Scatter — spacing score vs drive FG% (cross-player)
    # ─────────────────────────────────────────────────────────────────────────
    sc_x = df["big_spacing_score"].tolist()
    sc_y = (df["drive_fg_pct"] * 100).tolist()
    sc_c = [C_SHOOT if t == "shooting_big" else C_NOSHOOT for t in df["big_type"]]
    sc_txt = df["player_name"].str.split().str[-1].tolist()
    sc_bt  = df["big_type"].tolist()
    sc_big = df["big_player_name"].tolist()

    chart1 = {
        "data": [{
            "type": "scatter", "mode": "markers",
            "x": sc_x, "y": sc_y,
            "marker": {
                "color": sc_c, "size": 8, "opacity": 0.75,
                "line": {"color": "rgba(255,255,255,0.15)", "width": 1}
            },
            "text": [
                f"<b>{n}</b><br>Big: {b}<br>Big type: {t.replace('_',' ').title()}<br>"
                f"Spacing: {x:.2f}<br>Drive FG%: {y:.1f}%"
                for n, b, t, x, y in zip(sc_txt, sc_big, sc_bt, sc_x, sc_y)
            ],
            "hovertemplate": "%{text}<extra></extra>",
            "customdata": sc_bt,
        }],
        "layout": {
            "paper_bgcolor": C_CARD, "plot_bgcolor": C_CARD,
            "font": {"color": C_TEXT, "family": "Inter, sans-serif", "size": 12},
            "margin": {"l": 55, "r": 20, "t": 10, "b": 50},
            "xaxis": {
                "title": "Big's Spacing Score  (3PA per game, normalized 0–1)",
                "gridcolor": C_GRID, "zeroline": False, "color": C_MUTED,
                "range": [-0.05, 1.1]
            },
            "yaxis": {
                "title": "Drive FG%",
                "gridcolor": C_GRID, "zeroline": False, "color": C_MUTED,
                "ticksuffix": "%"
            },
            "shapes": [{
                "type": "line",
                "x0": 0.5, "x1": 0.5, "y0": 0, "y1": 1, "yref": "paper",
                "line": {"color": C_BORDER, "width": 1, "dash": "dot"}
            }],
            "annotations": [
                {
                    "x": 0.18, "y": 0.97, "xref": "paper", "yref": "paper",
                    "text": "Non-Shooting Big", "showarrow": False,
                    "font": {"color": C_NOSHOOT, "size": 10},
                    "bgcolor": "rgba(0,0,0,0)"
                },
                {
                    "x": 0.82, "y": 0.97, "xref": "paper", "yref": "paper",
                    "text": "Shooting Big", "showarrow": False,
                    "font": {"color": C_SHOOT, "size": 10},
                    "bgcolor": "rgba(0,0,0,0)"
                }
            ]
        }
    }

    # ─────────────────────────────────────────────────────────────────────────
    # Chart 2: Grouped horizontal bar — lineup win% by big type per PG
    # ─────────────────────────────────────────────────────────────────────────
    bar_pgs  = list(reversed(common_pgs[:10]))
    bar_short = [p.split()[-1] for p in bar_pgs]
    bar_s    = [shoot_w.loc[p, "lineup_win_pct"] * 100 for p in bar_pgs]
    bar_ns   = [noshoot_w.loc[p, "lineup_win_pct"] * 100 for p in bar_pgs]

    chart2 = {
        "data": [
            {
                "type": "bar", "orientation": "h",
                "name": "Shooting Big lineup",
                "x": bar_s, "y": bar_short,
                "marker": {"color": C_SHOOT, "opacity": 0.85},
                "text": [f"{v:.0f}%" for v in bar_s],
                "textposition": "outside", "textfont": {"size": 10, "color": C_TEXT},
                "hovertemplate": "<b>%{y}</b><br>Win%%: %{x:.1f}%%<extra>Shooting Big lineup</extra>"
            },
            {
                "type": "bar", "orientation": "h",
                "name": "Non-Shooting Big lineup",
                "x": bar_ns, "y": bar_short,
                "marker": {"color": C_NOSHOOT, "opacity": 0.85},
                "text": [f"{v:.0f}%" for v in bar_ns],
                "textposition": "outside", "textfont": {"size": 10, "color": C_TEXT},
                "hovertemplate": "<b>%{y}</b><br>Win%%: %{x:.1f}%%<extra>Non-Shooting Big lineup</extra>"
            }
        ],
        "layout": {
            "barmode": "group",
            "paper_bgcolor": C_CARD, "plot_bgcolor": C_CARD,
            "font": {"color": C_TEXT, "family": "Inter, sans-serif", "size": 12},
            "margin": {"l": 65, "r": 60, "t": 10, "b": 40},
            "xaxis": {
                "title": "Lineup Win%", "gridcolor": C_GRID,
                "ticksuffix": "%", "zeroline": False, "color": C_MUTED,
                "range": [0, 120]
            },
            "yaxis": {"gridcolor": C_GRID, "color": C_TEXT, "tickfont": {"size": 11}},
            "legend": {
                "orientation": "h", "x": 0.5, "xanchor": "center",
                "y": -0.14, "font": {"size": 10}, "bgcolor": "rgba(0,0,0,0)"
            },
            "bargap": 0.25, "bargroupgap": 0.06
        }
    }

    # ─────────────────────────────────────────────────────────────────────────
    # Chart 3: Diverging bar — win% delta per PG
    # ─────────────────────────────────────────────────────────────────────────
    deltas = [
        (p, (shoot_w.loc[p, "lineup_win_pct"] - noshoot_w.loc[p, "lineup_win_pct"]) * 100)
        for p in common_pgs
    ]
    deltas.sort(key=lambda x: x[1])
    div_names  = [p.split()[-1] for p, _ in deltas]
    div_values = [d for _, d in deltas]
    div_colors = [C_SHOOT if d >= 0 else C_NOSHOOT for d in div_values]

    chart3 = {
        "data": [{
            "type": "bar", "orientation": "h",
            "x": div_values, "y": div_names,
            "marker": {"color": div_colors, "opacity": 0.85},
            "text": [f"{v:+.0f}pp" for v in div_values],
            "textposition": "outside",
            "textfont": {"size": 10, "color": C_TEXT},
            "hovertemplate": "<b>%{y}</b><br>Win%% delta: %{x:+.1f}pp<extra></extra>"
        }],
        "layout": {
            "paper_bgcolor": C_CARD, "plot_bgcolor": C_CARD,
            "font": {"color": C_TEXT, "family": "Inter, sans-serif", "size": 12},
            "margin": {"l": 65, "r": 55, "t": 10, "b": 50},
            "xaxis": {
                "title": "Lineup Win% Delta  (shooting − non-shooting big)",
                "gridcolor": C_GRID, "zeroline": True, "zerolinecolor": C_BORDER,
                "zerolinewidth": 2, "ticksuffix": "pp", "color": C_MUTED
            },
            "yaxis": {"gridcolor": C_GRID, "color": C_TEXT, "tickfont": {"size": 11}},
        }
    }

    # ─────────────────────────────────────────────────────────────────────────
    # Chart 4: Grouped bar — avg drive stats by primary big type (cross-player)
    # ─────────────────────────────────────────────────────────────────────────
    metrics_cfg = [
        ("drive_fg_pct",          "Drive FG%",    100, "pp"),
        ("drives_per_game",       "Drives/Game",    1, ""),
        ("pts_per_drive_attempt", "Pts/Drive",       1, ""),
        ("drive_ast_rate",        "Ast Rate",      100, "pp"),
    ]
    m_labels = [m[1] for m in metrics_cfg]
    m_s  = [shoot_primary[m[0]].mean() * m[2]   for m in metrics_cfg]
    m_ns = [noshoot_primary[m[0]].mean() * m[2] for m in metrics_cfg]

    chart4 = {
        "data": [
            {
                "type": "bar", "name": f"Shooting Big (n={n_shoot})",
                "x": m_labels, "y": m_s,
                "marker": {"color": C_SHOOT, "opacity": 0.85},
                "text": [f"{v:.1f}" for v in m_s],
                "textposition": "outside", "textfont": {"size": 11, "color": C_TEXT},
                "hovertemplate": "<b>%{x}</b>: %{y:.2f}<extra>Shooting Big</extra>"
            },
            {
                "type": "bar", "name": f"Non-Shooting Big (n={n_noshoot})",
                "x": m_labels, "y": m_ns,
                "marker": {"color": C_NOSHOOT, "opacity": 0.85},
                "text": [f"{v:.1f}" for v in m_ns],
                "textposition": "outside", "textfont": {"size": 11, "color": C_TEXT},
                "hovertemplate": "<b>%{x}</b>: %{y:.2f}<extra>Non-Shooting Big</extra>"
            }
        ],
        "layout": {
            "barmode": "group",
            "paper_bgcolor": C_CARD, "plot_bgcolor": C_CARD,
            "font": {"color": C_TEXT, "family": "Inter, sans-serif", "size": 12},
            "margin": {"l": 50, "r": 30, "t": 10, "b": 50},
            "xaxis": {"gridcolor": C_GRID, "color": C_TEXT},
            "yaxis": {"gridcolor": C_GRID, "color": C_MUTED, "zeroline": False},
            "legend": {
                "orientation": "h", "x": 0.5, "xanchor": "center",
                "y": -0.2, "font": {"size": 10}, "bgcolor": "rgba(0,0,0,0)"
            },
            "bargap": 0.3, "bargroupgap": 0.05
        }
    }

    # ─────────────────────────────────────────────────────────────────────────
    # Chart 5: Radar — top-5 shooting big PGs vs top-5 non-shooting big PGs
    # ─────────────────────────────────────────────────────────────────────────
    def safe_norm(series, lo, hi):
        if hi == lo: return 0.5
        return float(((series.mean() - lo) / (hi - hi if hi == lo else hi - lo)))

    radar_dims = ["Drive FG%", "Drives/Game", "Pts/Drive", "Ast Rate", "TOV Control"]

    top_s  = shoot_primary.head(5)
    top_ns = noshoot_primary.head(5)

    def norm(val, lo, hi): return max(0.0, min(1.0, (val - lo) / (hi - lo))) if hi != lo else 0.5
    def group_radar(grp):
        return [
            norm(grp["drive_fg_pct"].mean(),          0.43, 0.58),
            norm(grp["drives_per_game"].mean(),         8,   20),
            norm(grp["pts_per_drive_attempt"].mean(),   1.1,  1.6),
            norm(grp["drive_ast_rate"].mean(),          0.05, 0.18),
            1 - norm(grp["drive_tov_rate"].mean(),      0.03, 0.12),
        ]

    r_s  = group_radar(top_s)
    r_ns = group_radar(top_ns)

    chart5 = {
        "data": [
            {
                "type": "scatterpolar", "fill": "toself",
                "name": "Shooting Big PGs",
                "r": r_s + [r_s[0]], "theta": radar_dims + [radar_dims[0]],
                "line": {"color": C_SHOOT, "width": 2},
                "fillcolor": "rgba(59,130,246,0.12)",
                "hovertemplate": "<b>%{theta}</b><br>Score: %{r:.2f}<extra>Shooting Big PGs</extra>"
            },
            {
                "type": "scatterpolar", "fill": "toself",
                "name": "Non-Shooting Big PGs",
                "r": r_ns + [r_ns[0]], "theta": radar_dims + [radar_dims[0]],
                "line": {"color": C_NOSHOOT, "width": 2},
                "fillcolor": "rgba(249,115,22,0.12)",
                "hovertemplate": "<b>%{theta}</b><br>Score: %{r:.2f}<extra>Non-Shooting Big PGs</extra>"
            }
        ],
        "layout": {
            "paper_bgcolor": C_CARD, "plot_bgcolor": C_CARD,
            "font": {"color": C_TEXT, "family": "Inter, sans-serif", "size": 11},
            "margin": {"l": 40, "r": 40, "t": 20, "b": 60},
            "polar": {
                "bgcolor": C_CARD,
                "radialaxis": {
                    "visible": True, "range": [0, 1],
                    "gridcolor": C_GRID, "linecolor": C_GRID,
                    "tickfont": {"size": 8, "color": C_MUTED},
                    "showticklabels": False
                },
                "angularaxis": {
                    "gridcolor": C_GRID, "linecolor": C_BORDER,
                    "tickfont": {"size": 11, "color": C_TEXT}
                }
            },
            "legend": {
                "orientation": "h", "x": 0.5, "xanchor": "center",
                "y": -0.1, "font": {"size": 10}, "bgcolor": "rgba(0,0,0,0)"
            }
        }
    }

    # ─────────────────────────────────────────────────────────────────────────
    # Table rows
    # ─────────────────────────────────────────────────────────────────────────
    table_rows = ""
    for p in common_pgs:
        s  = shoot_w.loc[p]
        ns = noshoot_w.loc[p]
        delta_w = (s["lineup_win_pct"] - ns["lineup_win_pct"]) * 100
        dc = C_SHOOT if delta_w >= 0 else C_NOSHOOT
        table_rows += f"""
        <tr>
          <td class="td-name">{p}</td>
          <td>{s.get('big_player_name','—')}</td>
          <td>{ns.get('big_player_name','—')}</td>
          <td class="mono">{s['drives_per_game']:.1f}</td>
          <td class="mono">{s['drive_fg_pct']*100:.1f}%</td>
          <td class="mono">{s['lineup_win_pct']*100:.0f}%</td>
          <td class="mono">{ns['lineup_win_pct']*100:.0f}%</td>
          <td class="mono" style="color:{dc};font-weight:600">{delta_w:+.0f}pp</td>
        </tr>"""

    # ── insight copy ──────────────────────────────────────────────────────────
    direction = "higher" if delta_fg > 0 else "lower"
    win_dir   = "higher" if delta_win > 0 else "lower"
    insight = (
        f"PGs whose primary lineup features a <span class='hl-blue'>shooting big</span> average "
        f"<strong>{avg_fg_shoot*100:.1f}% drive FG%</strong>, "
        f"versus <strong>{avg_fg_noshoot*100:.1f}%</strong> for those paired with a "
        f"<span class='hl-orange'>non-shooting big</span> — a "
        f"<strong>{abs(delta_fg)*100:.1f}pp gap</strong>. "
        f"Among the {len(common_pgs)} PGs with both lineup types, the shooting-big lineup "
        f"posts a <strong>{abs(delta_win)*100:.1f}pp {win_dir} win rate</strong> on average."
    )

    # ─────────────────────────────────────────────────────────────────────────
    # HTML
    # ─────────────────────────────────────────────────────────────────────────
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>NBA Floor Spacing &amp; PG Efficiency</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Fira+Code:wght@400;500&display=swap" rel="stylesheet">
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js" integrity="sha384-cCVCZkAjYNxaYKbM8lsArLznDF/SvMFr1jcZrvOpSTCa0W40ZAdLzHCEulnUa5i7" crossorigin="anonymous"></script>
<style>
  *,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
  :root{{
    --bg:{C_BG};--card:{C_CARD};--border:{C_BORDER};
    --text:{C_TEXT};--muted:{C_MUTED};
    --blue:{C_SHOOT};--orange:{C_NOSHOOT};
    --green:{C_GREEN};--purple:{C_PURPLE};
    --r:10px;
  }}
  html{{font-size:16px}}
  body{{background:var(--bg);color:var(--text);font-family:'Inter',sans-serif;
        padding-bottom:60px;-webkit-font-smoothing:antialiased}}

  /* top bar */
  .topbar{{background:linear-gradient(135deg,#0c1528 0%,#0a1020 100%);
           border-bottom:1px solid var(--border);padding:28px 48px 24px;
           display:flex;align-items:flex-end;justify-content:space-between;gap:24px}}
  .tag{{display:inline-flex;align-items:center;gap:6px;
        background:rgba(59,130,246,.12);border:1px solid rgba(59,130,246,.3);
        color:#93c5fd;font-size:11px;font-weight:500;letter-spacing:.08em;
        text-transform:uppercase;padding:4px 10px;border-radius:20px;margin-bottom:10px}}
  .tag::before{{content:'';width:6px;height:6px;background:#3b82f6;
                border-radius:50%;display:inline-block}}
  h1{{font-size:26px;font-weight:700;color:#f1f5f9;letter-spacing:-.4px;line-height:1.2}}
  .sub{{color:var(--muted);font-size:14px;margin-top:4px}}
  .meta{{display:flex;flex-direction:column;align-items:flex-end;gap:6px}}
  .pill{{background:var(--card);border:1px solid var(--border);border-radius:6px;
         padding:4px 12px;font-size:11px;color:var(--muted);
         font-family:'Fira Code',monospace;white-space:nowrap}}

  /* layout */
  .page{{padding:32px 48px;max-width:1600px;margin:0 auto}}
  .sec{{font-size:10px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;
        color:var(--muted);margin-bottom:14px;display:flex;align-items:center;gap:8px}}
  .sec::after{{content:'';flex:1;height:1px;background:var(--border)}}

  /* insight */
  .insight{{background:linear-gradient(90deg,rgba(59,130,246,.08),rgba(249,115,22,.06));
            border:1px solid rgba(59,130,246,.2);border-radius:var(--r);
            padding:16px 22px;margin-bottom:28px;display:flex;align-items:center;gap:14px}}
  .i-icon{{width:32px;height:32px;background:rgba(59,130,246,.15);border-radius:8px;
           display:flex;align-items:center;justify-content:center;flex-shrink:0}}
  .i-text{{font-size:13.5px;line-height:1.55;color:#94a3b8}}
  .i-text strong{{color:#e2e8f0}}
  .hl-blue{{color:#60a5fa;font-weight:600}}
  .hl-orange{{color:#fb923c;font-weight:600}}

  /* KPI */
  .kpi-row{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-bottom:28px}}
  .kpi{{background:var(--card);border:1px solid var(--border);border-radius:var(--r);
        padding:20px 22px;position:relative;overflow:hidden;
        transition:border-color .2s}}
  .kpi:hover{{border-color:rgba(59,130,246,.4)}}
  .kpi::before{{content:'';position:absolute;top:0;left:0;right:0;height:2px}}
  .kpi.b::before{{background:var(--blue)}}
  .kpi.o::before{{background:var(--orange)}}
  .kpi.g::before{{background:var(--green)}}
  .kpi.p::before{{background:var(--purple)}}
  .kpi-lbl{{font-size:11px;font-weight:500;color:var(--muted);
            text-transform:uppercase;letter-spacing:.06em;margin-bottom:8px}}
  .kpi-val{{font-family:'Fira Code',monospace;font-size:32px;font-weight:600;
            line-height:1;color:#f1f5f9}}
  .kpi-sub{{font-size:12px;color:var(--muted);margin-top:6px}}
  .badge{{display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;
          font-weight:600;font-family:'Fira Code',monospace;margin-top:4px}}
  .bp{{background:rgba(59,130,246,.15);color:#60a5fa}}
  .bn{{background:rgba(249,115,22,.15);color:#fb923c}}
  .bg{{background:rgba(16,185,129,.15);color:#34d399}}
  .bm{{background:rgba(139,92,246,.15);color:#a78bfa}}

  /* charts */
  .crow{{display:grid;gap:16px;margin-bottom:16px}}
  .c2{{grid-template-columns:1fr 1fr}}
  .c3{{grid-template-columns:3fr 2fr}}
  .ccard{{background:var(--card);border:1px solid var(--border);border-radius:var(--r);
          padding:20px;transition:border-color .2s}}
  .ccard:hover{{border-color:rgba(59,130,246,.3)}}
  .ctitle{{font-size:13px;font-weight:600;color:#cbd5e1;margin-bottom:3px}}
  .cdesc{{font-size:11px;color:var(--muted);margin-bottom:14px;line-height:1.45}}

  /* table */
  .tcard{{background:var(--card);border:1px solid var(--border);
          border-radius:var(--r);overflow:hidden;margin-top:16px}}
  .thead{{padding:16px 22px 14px;border-bottom:1px solid var(--border);
          display:flex;justify-content:space-between;align-items:center}}
  .ttitle{{font-size:13px;font-weight:600;color:#cbd5e1}}
  .tcount{{font-size:11px;color:var(--muted);font-family:'Fira Code',monospace}}
  .twrap{{overflow-x:auto}}
  table{{width:100%;border-collapse:collapse;font-size:13px}}
  th{{padding:10px 16px;text-align:left;font-size:10px;font-weight:600;
      text-transform:uppercase;letter-spacing:.08em;color:var(--muted);
      background:rgba(255,255,255,.02);border-bottom:1px solid var(--border);white-space:nowrap}}
  td{{padding:12px 16px;border-bottom:1px solid rgba(30,45,69,.6);color:#cbd5e1;white-space:nowrap}}
  tr:last-child td{{border-bottom:none}}
  tr:hover td{{background:rgba(59,130,246,.04)}}
  .td-name{{font-weight:500;color:#e2e8f0}}
  .mono{{font-family:'Fira Code',monospace}}

  /* footer */
  .footer{{text-align:center;padding:32px 0 0;font-size:11px;
           color:rgba(100,116,139,.5);font-family:'Fira Code',monospace;letter-spacing:.03em}}
  .footer span{{margin:0 10px}}

  /* note */
  .note{{font-size:10.5px;color:var(--muted);margin-top:10px;line-height:1.5;
         padding:10px 14px;background:rgba(255,255,255,.02);
         border-left:2px solid var(--border);border-radius:0 4px 4px 0}}
</style>
</head>
<body>

<div class="topbar">
  <div>
    <div class="tag">2024-25 NBA Regular Season</div>
    <h1>Floor Spacing &amp; Point Guard Drive Efficiency</h1>
    <p class="sub">Does a non-shooting big clog the lane — and does it show up in the numbers?</p>
  </div>
  <div class="meta">
    <div class="pill">n = {len(primary)} star PGs &middot; &ge; 6 drives/game</div>
    <div class="pill">{len(common_pgs)} PGs with both lineup types</div>
    <div class="pill">nba_api &rarr; GCS &rarr; BigQuery &rarr; dbt</div>
  </div>
</div>

<div class="page">

<div class="insight">
  <div class="i-icon">
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#60a5fa" stroke-width="2">
      <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/>
      <line x1="12" y1="16" x2="12.01" y2="16"/>
    </svg>
  </div>
  <div class="i-text">{insight}</div>
</div>

<!-- KPI row -->
<div class="sec">Key Metrics</div>
<div class="kpi-row">
  <div class="kpi b">
    <div class="kpi-lbl">Avg Drive FG% &middot; Shooting Big</div>
    <div class="kpi-val">{avg_fg_shoot*100:.1f}%</div>
    <div class="kpi-sub">n={n_shoot} PGs whose primary lineup spaces the floor</div>
  </div>
  <div class="kpi o">
    <div class="kpi-lbl">Avg Drive FG% &middot; Non-Shooting Big</div>
    <div class="kpi-val">{avg_fg_noshoot*100:.1f}%</div>
    <div class="kpi-sub">n={n_noshoot} PGs whose primary lineup clogs the paint</div>
  </div>
  <div class="kpi {'g' if delta_fg > 0 else 'o'}">
    <div class="kpi-lbl">Drive FG% Gap</div>
    <div class="kpi-val">{abs(delta_fg)*100:.1f}pp</div>
    <div class="kpi-sub">
      <span class="badge {'bp' if delta_fg > 0 else 'bn'}">{'+' if delta_fg > 0 else '-'} shooting big advantage</span>
    </div>
  </div>
  <div class="kpi p">
    <div class="kpi-lbl">Lineup Win% Gap</div>
    <div class="kpi-val">{abs(delta_win)*100:.1f}pp</div>
    <div class="kpi-sub">
      <span class="badge {'bp' if delta_win > 0 else 'bn'}">{'shooting' if delta_win > 0 else 'non-shooting'} big lineup wins more</span>
    </div>
  </div>
</div>

<!-- Row 1: scatter + radar -->
<div class="sec">Spacing Correlation &amp; Drive Profile</div>
<div class="crow c3">
  <div class="ccard">
    <div class="ctitle">Big Spacing Score vs PG Drive FG%</div>
    <div class="cdesc">Each point is one PG in one lineup condition. A trend toward the upper-right confirms the floor-spacing hypothesis across all {len(df)} observations.</div>
    <div id="c1"></div>
  </div>
  <div class="ccard">
    <div class="ctitle">Drive Profile: Shooting Big PGs vs Non-Shooting Big PGs</div>
    <div class="cdesc">Normalised across 5 dimensions. Compares the top-5 PGs from each group on a composite drive efficiency profile.</div>
    <div id="c5"></div>
  </div>
</div>

<!-- Row 2: win% bar + diverging -->
<div class="sec" style="margin-top:16px">Lineup Win% by Big Type</div>
<div class="crow c2">
  <div class="ccard">
    <div class="ctitle">Lineup Win% &mdash; Shooting Big vs Non-Shooting Big</div>
    <div class="cdesc">For the {len(common_pgs)} PGs whose team runs both lineup types (&ge;20 min each), the win rate of each lineup configuration.</div>
    <div id="c2"></div>
  </div>
  <div class="ccard">
    <div class="ctitle">Win% Delta per PG &mdash; Shooting minus Non-Shooting Big</div>
    <div class="cdesc">Positive = shooting-big lineup wins more games. Sorted by magnitude of difference.</div>
    <div id="c3"></div>
  </div>
</div>

<!-- Row 3: grouped bar metrics -->
<div class="sec" style="margin-top:16px">Cross-Player Drive Metric Comparison</div>
<div class="ccard">
  <div class="ctitle">Average Drive Metrics &mdash; PGs by Primary Lineup Big Type</div>
  <div class="cdesc">Season averages for high-usage PGs (6+ drives/game), split by the big man type in their highest-minute lineup.</div>
  <div id="c4"></div>
  <div class="note">Note: Drive efficiency metrics (FG%, drives/game, pts/drive) reflect each PG's season average, paired with the big-man type from their most-used lineup. This is a cross-sectional comparison across players, not a within-player split.</div>
</div>

<!-- Table -->
<div class="sec" style="margin-top:16px">Full Player Breakdown</div>
<div class="tcard">
  <div class="thead">
    <div class="ttitle">Lineup Win% &mdash; Shooting Big vs Non-Shooting Big</div>
    <div class="tcount">{len(common_pgs)} players with both lineup types</div>
  </div>
  <div class="twrap">
    <table>
      <thead><tr>
        <th>Player</th>
        <th>Shooting Big</th>
        <th>Non-Shooting Big</th>
        <th>Drives/Game</th>
        <th>Season Drive FG%</th>
        <th>Win% (shoot)</th>
        <th>Win% (no shoot)</th>
        <th>Win% &Delta;</th>
      </tr></thead>
      <tbody>{table_rows}</tbody>
    </table>
  </div>
</div>

</div>

<div class="footer">
  <span>NBA Stats API</span><span>&middot;</span>
  <span>Google Cloud Storage</span><span>&middot;</span>
  <span>BigQuery</span><span>&middot;</span>
  <span>dbt Core</span><span>&middot;</span>
  <span>Cloud Run</span><span>&middot;</span>
  <span>2024-25 Regular Season</span>
</div>

<script>
const cfg = {{responsive:true, displayModeBar:false}};
Plotly.newPlot('c1', {j(chart1['data'])}, {{...{j(chart1['layout'])}, height:380}}, cfg);
Plotly.newPlot('c5', {j(chart5['data'])}, {{...{j(chart5['layout'])}, height:380}}, cfg);
Plotly.newPlot('c2', {j(chart2['data'])}, {{...{j(chart2['layout'])}, height:380}}, cfg);
Plotly.newPlot('c3', {j(chart3['data'])}, {{...{j(chart3['layout'])}, height:380}}, cfg);
Plotly.newPlot('c4', {j(chart4['data'])}, {{...{j(chart4['layout'])}, height:220}}, cfg);
window.addEventListener('resize', () =>
  ['c1','c2','c3','c4','c5'].forEach(id => Plotly.Plots.resize(id))
);
</script>
</body>
</html>"""

    return html


def main():
    print("[dashboard] Fetching data from BigQuery...")
    df = fetch_data()
    print("[dashboard] Building dashboard...")
    html = build_dashboard(df)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[dashboard] Saved -> {out}")
    webbrowser.open(f"file:///{out.replace(chr(92), '/')}")


if __name__ == "__main__":
    main()
