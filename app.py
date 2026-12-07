from __future__ import annotations

import base64
import html
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from core import (
    CANTEENS,
    best_canteen_window,
    campus_recommendation,
    canteen_snapshot,
    crowd_at,
    parse_task,
    priority_style,
)
from llm_bridge import get_llm_config, has_llm_config, parse_task_with_llm, test_llm_connection


st.set_page_config(
    page_title="校园节奏 · AI 效率助手",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

SAMPLE_TEXT = "今天下午3点前完成校园跑，预计需要1小时"
DEMO_TASK_VERSION = "campus-run-60-v1"
CAMPUS_ART_PATH = Path(__file__).resolve().parent / "assets" / "campus_story.png"
CAMPUS_ART = base64.b64encode(CAMPUS_ART_PATH.read_bytes()).decode("ascii")

st.markdown(
    """
    <style>
    :root {
        --ink: #172826;
        --muted: #61716E;
        --paper: #F4F7F5;
        --surface: #FFFFFF;
        --line: #DDE6E2;
        --teal: #166C62;
        --teal-soft: #E5F2EE;
        --amber: #D97706;
        --red: #B83B3B;
        --navy: #18334A;
    }
    html, body, [class*="css"] {
        font-family: "Microsoft YaHei UI", "PingFang SC", "Noto Sans SC", sans-serif;
        color: var(--ink);
    }
    [data-testid="stAppViewContainer"] {
        background:
            linear-gradient(90deg, rgba(22,108,98,.028) 1px, transparent 1px),
            linear-gradient(rgba(22,108,98,.028) 1px, transparent 1px),
            var(--paper);
        background-size: 28px 28px;
    }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stToolbar"] { right: 1rem; }
    [data-testid="stSidebar"] {
        background: #EDF3F0;
        border-right: 1px solid var(--line);
    }
    [data-testid="stSidebar"] .block-container { padding-top: 1.25rem; }
    .block-container {
        max-width: 1180px;
        padding-top: 1.5rem;
        padding-bottom: 3rem;
    }
    h1, h2, h3 { letter-spacing: 0; color: var(--ink); }
    p, label, [data-testid="stMarkdownContainer"] { letter-spacing: 0; }

    .topbar {
        display: flex;
        align-items: center;
        gap: 14px;
        padding: 6px 0 22px 0;
        border-bottom: 1px solid var(--line);
        margin-bottom: 22px;
    }
    .brandmark {
        width: 44px;
        height: 44px;
        border-radius: 8px;
        background: var(--navy);
        color: white;
        display: flex;
        align-items: center;
        justify-content: center;
        font-family: "Microsoft YaHei UI", sans-serif;
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 1px;
        box-shadow: inset 0 -10px 20px rgba(255,255,255,.04);
    }
    .topbar-title { flex: 1; }
    .topbar-title h1 {
        font-size: 24px;
        line-height: 1.15;
        margin: 0 0 3px 0;
        font-weight: 700;
    }
    .topbar-title p {
        margin: 0;
        color: var(--muted);
        font-size: 13px;
    }
    .status-pill {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: var(--teal-soft);
        color: var(--teal);
        padding: 8px 12px;
        border: 1px solid rgba(22,108,98,.16);
        border-radius: 999px;
        font-size: 12px;
        font-weight: 650;
        white-space: nowrap;
    }
    .status-dot {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #1F9A6B;
    }
    .section-heading {
        display: flex;
        justify-content: space-between;
        align-items: flex-end;
        margin: 2px 0 12px 0;
    }
    .section-heading h2 {
        margin: 0;
        font-size: 18px;
        font-weight: 700;
    }
    .section-heading span {
        color: var(--muted);
        font-size: 12px;
    }
    .metric-card {
        min-height: 122px;
        background: var(--surface);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 17px 17px 15px 17px;
        box-shadow: 0 5px 18px rgba(23,40,38,.035);
    }
    .metric-label {
        color: var(--muted);
        font-size: 12px;
        margin-bottom: 12px;
        font-weight: 600;
    }
    .metric-value {
        font-size: 22px;
        line-height: 1.2;
        font-weight: 720;
        color: var(--ink);
    }
    .metric-note {
        font-size: 12px;
        color: var(--muted);
        margin-top: 9px;
        line-height: 1.5;
    }
    .metric-accent {
        display: inline-block;
        width: 22px;
        height: 3px;
        background: var(--teal);
        margin-bottom: 10px;
        border-radius: 2px;
    }
    .panel {
        background: var(--surface);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 18px 19px;
    }
    .result-title {
        font-size: 17px;
        font-weight: 700;
        line-height: 1.45;
        margin-bottom: 7px;
    }
    .small-meta {
        color: var(--muted);
        font-size: 12px;
        line-height: 1.6;
    }
    .priority-tag {
        display: inline-block;
        padding: 3px 9px;
        border-radius: 999px;
        color: white;
        font-size: 11px;
        font-weight: 700;
        margin-left: 8px;
        vertical-align: 2px;
    }
    .action-box {
        background: #F6FAF8;
        border-left: 3px solid var(--teal);
        border-radius: 0 6px 6px 0;
        padding: 13px 15px;
        color: #2C403D;
        font-size: 13px;
        line-height: 1.7;
    }
    .timeline-item {
        display: grid;
        grid-template-columns: 90px 18px 1fr;
        gap: 10px;
        min-height: 55px;
        align-items: start;
    }
    .timeline-time {
        color: var(--navy);
        font-weight: 700;
        font-size: 13px;
        padding-top: 2px;
    }
    .timeline-rule {
        position: relative;
        min-height: 55px;
        display: flex;
        justify-content: center;
    }
    .timeline-rule:before {
        content: "";
        position: absolute;
        top: 7px;
        bottom: -7px;
        width: 1px;
        background: var(--line);
    }
    .timeline-dot {
        width: 9px;
        height: 9px;
        margin-top: 4px;
        border-radius: 50%;
        background: var(--teal);
        border: 2px solid white;
        box-shadow: 0 0 0 1px var(--teal);
        z-index: 1;
    }
    .timeline-copy strong {
        font-size: 13px;
        display: block;
        margin-bottom: 4px;
    }
    .timeline-copy span {
        color: var(--muted);
        font-size: 12px;
    }
    .canteen-card {
        background: var(--surface);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 17px;
        min-height: 196px;
    }
    .canteen-name {
        font-weight: 700;
        font-size: 15px;
        margin-bottom: 4px;
    }
    .canteen-feature {
        color: var(--muted);
        font-size: 12px;
        margin-bottom: 17px;
    }
    .canteen-index {
        display: flex;
        align-items: baseline;
        gap: 7px;
        margin-bottom: 9px;
    }
    .canteen-index strong { font-size: 30px; line-height: 1; }
    .canteen-index span { font-size: 12px; font-weight: 700; }
    .bar-track {
        height: 6px;
        background: #E9EFEC;
        border-radius: 999px;
        overflow: hidden;
        margin-bottom: 12px;
    }
    .bar-fill { height: 100%; border-radius: 999px; }
    .canteen-foot {
        display: flex;
        justify-content: space-between;
        color: var(--muted);
        font-size: 12px;
    }
    .recommend-strip {
        background: var(--navy);
        color: white;
        border-radius: 8px;
        padding: 18px 20px;
        display: flex;
        gap: 28px;
        align-items: center;
    }
    .recommend-strip .lead {
        flex: 1;
        min-width: 220px;
    }
    .recommend-strip .eyebrow {
        color: #A8C7C3;
        font-size: 11px;
        text-transform: uppercase;
        font-weight: 700;
        margin-bottom: 7px;
        letter-spacing: .07em;
    }
    .recommend-strip h3 {
        color: white;
        margin: 0;
        font-size: 18px;
    }
    .recommend-stat {
        min-width: 100px;
        border-left: 1px solid rgba(255,255,255,.17);
        padding-left: 20px;
    }
    .recommend-stat strong { display: block; font-size: 19px; }
    .recommend-stat span { color: #B9C9D2; font-size: 11px; }
    .task-row {
        background: var(--surface);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 14px 16px;
        margin-bottom: 9px;
    }
    .task-row-title { font-weight: 650; font-size: 14px; }
    .task-row-meta { color: var(--muted); font-size: 12px; margin-top: 4px; }
    .footer-note {
        border-top: 1px solid var(--line);
        margin-top: 28px;
        padding-top: 14px;
        color: #7A8986;
        font-size: 11px;
        line-height: 1.6;
    }
    .sidebar-title {
        font-size: 13px;
        font-weight: 700;
        color: var(--navy);
        margin: 5px 0 8px 0;
    }
    .sidebar-note {
        color: var(--muted);
        font-size: 12px;
        line-height: 1.6;
        margin: 4px 0 16px 0;
    }

    div[data-testid="stForm"] {
        background: var(--surface);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 16px;
    }
    div[data-testid="stTextArea"] textarea {
        border-color: var(--line);
        background: #FBFCFB;
        font-size: 14px;
        line-height: 1.7;
    }
    div[data-testid="stTextArea"] textarea:focus {
        border-color: var(--teal);
        box-shadow: 0 0 0 1px var(--teal);
    }
    .stButton > button, .stFormSubmitButton > button {
        border-radius: 6px;
        border: 1px solid var(--navy);
        background: var(--navy);
        color: white;
        font-weight: 650;
        min-height: 40px;
        box-shadow: none;
    }
    .stButton > button:hover, .stFormSubmitButton > button:hover {
        background: #244961;
        border-color: #244961;
        color: white;
    }
    button[data-baseweb="tab"] {
        font-size: 14px;
        font-weight: 650;
        color: var(--muted);
        padding-left: 3px;
        padding-right: 3px;
    }
    button[data-baseweb="tab"][aria-selected="true"] { color: var(--teal); }
    div[data-baseweb="tab-highlight"] { background-color: var(--teal); height: 2px; }
    div[data-baseweb="tab-border"] { background: var(--line); }
    [data-testid="stLineChart"] {
        background: var(--surface);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 12px 12px 5px 12px;
    }
    [data-testid="stDataFrame"] {
        border: 1px solid var(--line);
        border-radius: 8px;
        overflow: hidden;
    }
    @media (max-width: 760px) {
        .block-container { padding-left: 1rem; padding-right: 1rem; }
        .topbar { align-items: flex-start; flex-wrap: wrap; }
        .status-pill { margin-left: 58px; }
        .metric-value { font-size: 19px; }
        .recommend-strip { flex-direction: column; align-items: stretch; gap: 14px; }
        .recommend-stat { border-left: 0; border-top: 1px solid rgba(255,255,255,.17); padding: 12px 0 0 0; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <style>
    :root {
        --ink: #203047;
        --muted: #6C706F;
        --paper: #F6F1E8;
        --surface: #FFFDF8;
        --line: #E4D9C8;
        --coral: #E85D4A;
        --coral-soft: #FBE2DC;
        --sun: #FFD666;
        --sun-soft: #FFE8AE;
        --cobalt: #3159B7;
        --cobalt-soft: #DFE6FB;
        --leaf: #178B6B;
        --leaf-soft: #D3EBDD;
        --navy: #18334A;
    }
    [data-testid="stAppViewContainer"] {
        background-color: var(--paper);
        background-image: radial-gradient(rgba(108, 85, 59, .13) .65px, transparent .65px);
        background-size: 18px 18px;
    }
    [data-testid="stSidebar"] {
        background: #FFF9ED;
        border-right: 2px solid #E7D9C4;
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        color: #59615F;
    }
    .block-container {
        max-width: 1200px;
        padding-top: 1.15rem;
    }
    .hero-card {
        display: flex;
        min-height: 254px;
        background: #FFF9ED;
        border: 1px solid #E5D7C2;
        border-radius: 8px;
        padding: 28px 26px 20px 30px;
        margin: 2px 0 24px 0;
        overflow: hidden;
        box-shadow: 6px 7px 0 rgba(49, 89, 183, .08);
    }
    .hero-copy {
        flex: 1;
        min-width: 0;
        z-index: 1;
    }
    .hero-date {
        display: inline-block;
        background: var(--coral);
        color: white;
        padding: 6px 11px;
        border-radius: 5px;
        font-size: 12px;
        font-weight: 700;
        margin-bottom: 18px;
    }
    .hero-card h1 {
        max-width: 640px;
        font-size: 30px;
        line-height: 1.32;
        margin: 0 0 9px 0;
        color: var(--ink);
        font-weight: 750;
    }
    .hero-card p {
        max-width: 560px;
        margin: 0;
        color: #686E6E;
        font-size: 14px;
        line-height: 1.7;
    }
    .hero-chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 20px;
    }
    .hero-chip {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        border: 1px solid transparent;
        border-radius: 5px;
        padding: 6px 10px;
        font-size: 12px;
        font-weight: 650;
        white-space: nowrap;
    }
    .chip-coral { background: var(--coral-soft); color: #A63D31; border-color: #F3B9AE; }
    .chip-sun { background: var(--sun-soft); color: #7B5710; border-color: #EDC663; }
    .chip-blue { background: var(--cobalt-soft); color: #27468D; border-color: #B9C8F0; }
    .hero-art {
        width: 390px;
        flex: 0 0 390px;
        align-self: flex-end;
        margin: 0 -17px -18px 8px;
    }
    .hero-art img { width: 100%; display: block; }

    .section-heading {
        align-items: center;
        margin: 4px 0 13px 0;
    }
    .section-heading h2 {
        font-size: 19px;
        display: flex;
        align-items: center;
        gap: 9px;
    }
    .section-heading h2:before {
        content: "";
        width: 10px;
        height: 18px;
        border-radius: 3px;
        background: var(--coral);
        transform: rotate(-4deg);
    }
    .section-heading span { color: #7A7C77; }

    .metric-card {
        min-height: 132px;
        border: 1px solid transparent;
        box-shadow: 3px 4px 0 rgba(32, 48, 71, .07);
    }
    .metric-card.tone-coral { background: var(--coral); border-color: #D94E3C; }
    .metric-card.tone-sun { background: var(--sun); border-color: #E7B936; }
    .metric-card.tone-blue { background: var(--cobalt); border-color: #244896; }
    .metric-card.tone-mint { background: var(--leaf-soft); border-color: #B8DCCB; }
    .metric-card.tone-coral .metric-label,
    .metric-card.tone-coral .metric-note,
    .metric-card.tone-blue .metric-label,
    .metric-card.tone-blue .metric-note { color: rgba(255,255,255,.82); }
    .metric-card.tone-coral .metric-value,
    .metric-card.tone-blue .metric-value { color: white; }
    .metric-card.tone-sun .metric-label,
    .metric-card.tone-sun .metric-note { color: #765616; }
    .metric-card.tone-mint .metric-label,
    .metric-card.tone-mint .metric-note { color: #3E6858; }
    .metric-accent {
        width: 28px;
        height: 4px;
        background: currentColor !important;
        opacity: .7;
    }

    div[data-testid="stForm"] {
        background: #FFFDF8;
        border: 1.5px solid #DED1BC;
        border-top: 5px solid var(--cobalt);
        box-shadow: 4px 5px 0 rgba(49,89,183,.06);
    }
    div[data-testid="stTextArea"] textarea {
        background: #FFFBF2;
        border-color: #DCCDB6;
    }
    div[data-testid="stTextArea"] textarea:focus {
        border-color: var(--coral);
        box-shadow: 0 0 0 1px var(--coral);
    }
    .stButton > button, .stFormSubmitButton > button {
        background: var(--coral);
        border-color: #D64E3D;
        border-radius: 6px;
        min-height: 42px;
    }
    .stButton > button:hover, .stFormSubmitButton > button:hover {
        background: #D64E3D;
        border-color: #C14334;
    }
    .panel {
        background: #FFFDF8;
        border-color: #DED2C0;
        box-shadow: 3px 4px 0 rgba(32,48,71,.045);
    }
    .action-box {
        background: #FFF3D0;
        border-left: 4px solid var(--sun);
        color: #4E4A3B;
    }
    .timeline-item:nth-child(2n) .timeline-dot { background: var(--coral); box-shadow: 0 0 0 1px var(--coral); }
    .timeline-item:nth-child(3n) .timeline-dot { background: var(--cobalt); box-shadow: 0 0 0 1px var(--cobalt); }
    .timeline-time { color: var(--cobalt); }

    button[data-baseweb="tab"] {
        padding: 10px 5px;
        font-size: 14px;
    }
    button[data-baseweb="tab"][aria-selected="true"] { color: var(--coral); }
    div[data-baseweb="tab-highlight"] { background-color: var(--coral); height: 3px; }
    div[data-baseweb="tab-border"] { background: #DDD0BC; }

    .canteen-card {
        min-height: 205px;
        border: 1px solid #DED2C0;
        box-shadow: 3px 4px 0 rgba(32,48,71,.05);
    }
    .canteen-card.canteen-0 { background: #E3F1E8; border-top: 5px solid var(--leaf); }
    .canteen-card.canteen-1 { background: #FFF0C9; border-top: 5px solid #DDA81D; }
    .canteen-card.canteen-2 { background: #FCE8E2; border-top: 5px solid var(--coral); }
    .bar-track { background: rgba(255,255,255,.76); height: 8px; }
    .recommend-strip {
        display: grid;
        grid-template-columns: 1.8fr .8fr .8fr .9fr;
        gap: 0;
        padding: 0;
        overflow: hidden;
        color: var(--ink);
        background: #FFFDF8;
        border: 1px solid #DCD0BE;
        box-shadow: 4px 5px 0 rgba(32,48,71,.06);
    }
    .recommend-strip .lead {
        background: var(--cobalt);
        color: white;
        padding: 20px 22px;
        min-width: 0;
    }
    .recommend-strip .eyebrow { color: #D5DFFF; letter-spacing: 0; text-transform: none; }
    .recommend-strip h3 { color: white; font-size: 19px; }
    .recommend-stat {
        min-width: 0;
        padding: 20px 16px;
        border-left: 1px solid rgba(32,48,71,.1);
    }
    .recommend-stat:nth-child(2) { background: #FFF0C9; }
    .recommend-stat:nth-child(3) { background: #FCE3DC; }
    .recommend-stat:nth-child(4) { background: #DFEEE5; }
    .recommend-stat strong { font-size: 20px; }
    .recommend-stat span { color: #626764; }

    .task-row {
        background: #FFFDF8;
        border: 1px solid #DED2C0;
        border-left: 6px solid var(--cobalt);
        box-shadow: 2px 3px 0 rgba(32,48,71,.04);
    }
    .task-row:nth-of-type(2) { border-left-color: var(--sun); }
    .task-row:nth-of-type(3) { border-left-color: var(--leaf); }

    [data-testid="stLineChart"], [data-testid="stArrowVegaLiteChart"] {
        background: #FFFDF8;
        border: 1px solid #DED2C0;
        border-radius: 8px;
        padding: 12px;
        box-shadow: 3px 4px 0 rgba(32,48,71,.04);
    }
    .sidebar-title {
        display: inline-block;
        color: #A33C31;
        background: #FBE0DA;
        border-radius: 4px;
        padding: 4px 8px;
        margin-top: 10px;
    }
    .sidebar-title:nth-of-type(3) { color: #27468D; background: #DFE6FB; }
    .sidebar-brand {
        background: var(--cobalt);
        color: white;
        border-radius: 8px;
        padding: 15px 14px 14px 14px;
        margin: 0 0 18px 0;
        box-shadow: 4px 5px 0 rgba(32,48,71,.12);
    }
    .sidebar-brand strong {
        display: block;
        font-size: 20px;
        line-height: 1.25;
        margin-bottom: 4px;
    }
    .sidebar-brand span {
        color: #DBE4FF;
        font-size: 11px;
        line-height: 1.5;
    }
    .sidebar-highlight {
        border: 1px solid #E3C55F;
        border-radius: 6px;
        background: #FFF0BF;
        padding: 11px 12px;
        color: #6E5417;
        font-size: 12px;
        line-height: 1.65;
        margin: 8px 0 15px 0;
    }
    .sidebar-note {
        background: #FFFDF8;
        border: 1px solid #E4D7C3;
        border-radius: 6px;
        padding: 10px 11px;
        margin: 7px 0 15px 0;
    }
    .footer-note {
        border-top: 2px dashed #D7C7B0;
        color: #7B7B74;
    }
    @media (max-width: 900px) {
        .hero-card { min-height: 230px; }
        .hero-card h1 { font-size: 26px; }
        .hero-art { width: 300px; flex-basis: 300px; margin-right: -38px; }
    }
    @media (max-width: 760px) {
        .block-container { padding-left: .85rem; padding-right: .85rem; }
        .hero-card {
            display: block;
            min-height: 0;
            padding: 20px 18px 16px 18px;
            box-shadow: 4px 5px 0 rgba(49,89,183,.08);
        }
        .hero-card h1 { font-size: 23px; }
        .hero-card p { font-size: 13px; }
        .hero-art {
            width: 220px;
            margin: 7px -25px -23px auto;
        }
        .hero-date { margin-bottom: 13px; }
        .hero-chips { margin-top: 14px; gap: 6px; }
        .hero-chip { font-size: 11px; padding: 5px 8px; }
        .metric-value { font-size: 19px; }
        .recommend-strip { grid-template-columns: 1fr 1fr; }
        .recommend-strip .lead { grid-column: 1 / -1; }
        .recommend-stat { border-top: 1px solid rgba(32,48,71,.1); border-left: 0; }
        .recommend-stat:nth-child(2), .recommend-stat:nth-child(4) { border-right: 1px solid rgba(32,48,71,.1); }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def metric_card(label: str, value: str, note: str, accent: str = "#166C62", tone: str = "mint") -> None:
    st.markdown(
        f"""
        <div class="metric-card tone-{tone}">
            <div class="metric-accent" style="background:{accent};"></div>
            <div class="metric-label">{html.escape(label)}</div>
            <div class="metric-value">{html.escape(value)}</div>
            <div class="metric-note">{html.escape(note)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


with st.sidebar:
    st.markdown(
        """
        <div class="sidebar-brand">
            <strong>校园节奏</strong>
            <span>把今天安排得松一点</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown('<div class="sidebar-title">看哪个时段</div>', unsafe_allow_html=True)
    clock_choice = st.radio(
        "场景时钟",
        ["午餐高峰 · 12:10", "晚餐高峰 · 18:05", "实时时间"],
        label_visibility="collapsed",
    )
    now = datetime.now()
    if clock_choice.startswith("午餐"):
        now = now.replace(hour=12, minute=10, second=0, microsecond=0)
    elif clock_choice.startswith("晚餐"):
        now = now.replace(hour=18, minute=5, second=0, microsecond=0)
    st.markdown(
        f'<div class="sidebar-note">当前演示时刻<br><strong>{now:%Y-%m-%d %H:%M}</strong></div>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="sidebar-title">大模型 API</div>', unsafe_allow_html=True)
    provider_presets = {
        "DeepSeek": {"base": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
        "通义千问": {
            "base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "model": "qwen-plus",
        },
        "OpenAI": {"base": "https://api.openai.com/v1", "model": "gpt-4.1-mini"},
        "自定义": {"base": "", "model": ""},
    }
    provider = st.selectbox("API 服务商", list(provider_presets), label_visibility="collapsed")
    preset = provider_presets[provider]
    env_available = has_llm_config()
    with st.expander("填写 API 配置", expanded=not env_available):
        api_key_input = st.text_input(
            "API 密钥",
            type="password",
            key="api_key_input",
            help="密钥只保存在当前会话，不写入项目文件。",
        )
        api_base_input = st.text_input(
            "接口地址",
            value=preset["base"],
            key=f"api_base_{provider}",
        )
        model_input = st.text_input(
            "模型名称",
            value=preset["model"],
            key=f"api_model_{provider}",
        )
        if st.button("测试 API 连接", icon=":material/wifi_tethering:", use_container_width=True):
            with st.spinner("正在请求 API..."):
                test_ok, test_message = test_llm_connection(
                    api_key=api_key_input,
                    api_base=api_base_input,
                    model=model_input,
                )
            st.session_state.api_test_ok = test_ok
            st.session_state.api_test_message = test_message

        if st.session_state.get("api_test_message"):
            if st.session_state.get("api_test_ok"):
                st.success(st.session_state.api_test_message)
            else:
                st.error(st.session_state.api_test_message)

        st.caption("也支持通过环境变量 AI_API_KEY、AI_API_BASE、AI_MODEL 配置。")

    llm_available = bool(api_key_input or env_available)
    use_llm = st.toggle("使用 API 解析任务", value=llm_available, disabled=not llm_available)
    if use_llm:
        active_config = get_llm_config(api_key_input, api_base_input, model_input)
        st.markdown(
            f'<div class="sidebar-note">API 模式已开启<br><strong>{html.escape(active_config["model"])}</strong></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown('<div class="sidebar-note">当前使用本地解析，不发送网络请求。</div>', unsafe_allow_html=True)

    st.markdown('<div class="sidebar-title">今天的小目标</div>', unsafe_allow_html=True)
    st.markdown(
        """
        <div class="sidebar-highlight">
        先完成最重要的一件，再去吃饭。<br>
        留一点空白给临时发生的事。
        </div>
        """,
        unsafe_allow_html=True,
    )


if st.session_state.get("demo_task_version") != DEMO_TASK_VERSION:
    st.session_state.plan = parse_task(SAMPLE_TEXT, now=now)
    st.session_state.task_text_input = SAMPLE_TEXT
    st.session_state.demo_task_version = DEMO_TASK_VERSION

plan = st.session_state.plan
canteen = campus_recommendation(now)
current_best = canteen["current_best"]
best_item, best_time = best_canteen_window(current_best, now)
if plan.get("ai_error"):
    st.warning(f"API 调用未成功，已回退本地解析：{plan['ai_error']}")

hour = now.hour
if hour < 11:
    greeting = "早上好"
elif hour < 14:
    greeting = "中午好"
elif hour < 18:
    greeting = "下午好"
else:
    greeting = "晚上好"
weekday_text = "一二三四五六日"[now.weekday()]

st.markdown(
    f"""
    <div class="hero-card">
        <div class="hero-copy">
            <div class="hero-date">{now:%m月%d日} · 周{weekday_text}</div>
            <h1>{greeting}，先抓住今天最重要的两件事。</h1>
            <p>把截止时间、专注空档和吃饭时间放在一起看，少一点来回切换，晚上也能留点自己的时间。</p>
            <div class="hero-chips">
                <span class="hero-chip chip-coral">高优先级 {1 if plan['priority'] == '高' else 0} 项</span>
                <span class="hero-chip chip-sun">预计 {plan['duration_minutes']} 分钟</span>
                <span class="hero-chip chip-blue">建议 {best_time:%H:%M} 去吃饭</span>
            </div>
        </div>
        <div class="hero-art">
            <img src="data:image/png;base64,{CAMPUS_ART}" alt="校园插画">
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="section-heading"><h2>今天先看这里</h2><span>按重要性和时间窗口排好</span></div>',
    unsafe_allow_html=True,
)
k1, k2, k3, k4 = st.columns(4)
with k1:
    metric_card("最要紧的事", plan["title"], f"截止 {plan['deadline_text']}", "#FFFFFF", "coral")
with k2:
    hours_left_text = f"{plan['hours_left']:g} 小时" if plan["hours_left"] >= 1 else f"{round(plan['hours_left'] * 60)} 分钟"
    metric_card("还剩多少时间", hours_left_text, f"预计要花 {plan['duration_text']}", "#7B5710", "sun")
with k3:
    focus_blocks = len(plan["schedule_blocks"])
    metric_card("分几段完成", f"{focus_blocks} 个时段", "每段不超过 45 分钟", "#FFFFFF", "blue")
with k4:
    metric_card("几点去吃饭", best_time.strftime("%H:%M"), f"{current_best['name']} · 约等 {best_item['wait_minutes']} 分钟", "#3E6858", "mint")

st.write("")
tab_schedule, tab_canteen, tab_tasks = st.tabs(["安排今天", "去哪儿吃饭", "这一周"])

with tab_schedule:
    left, right = st.columns([1.08, 1], gap="large")
    with left:
        with st.form("task_form", clear_on_submit=False):
            task_text = st.text_area(
                "今天有什么事",
                height=110,
                placeholder="例如：今天下午3点前完成校园跑，预计需要1小时",
                key="task_text_input",
            )
            submitted = st.form_submit_button("帮我排一下", icon=":material/edit_calendar:", use_container_width=True)
        if submitted:
            try:
                st.session_state.plan = (
                    parse_task_with_llm(
                        task_text,
                        now=now,
                        api_key=api_key_input,
                        api_base=api_base_input,
                        model=model_input,
                    )
                    if use_llm
                    else parse_task(task_text, now=now)
                )
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

        st.markdown(
            f"""
            <div class="panel" style="margin-top:16px;">
                <div class="small-meta" style="margin-bottom:9px;">我听到的是</div>
                <div class="result-title">
                    {html.escape(plan['title'])}
                    <span class="priority-tag" style="background:{priority_style(plan['priority'])};">{plan['priority']}优先级</span>
                </div>
                <div class="small-meta">{plan['ai_mode']} · {plan['category']} · 紧迫度 {plan['urgency_score']}/100</div>
                <div class="action-box" style="margin-top:16px;">{html.escape(plan['next_action'])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right:
        st.markdown(
            '<div class="section-heading"><h2>今天怎么走</h2><span>中间留一点喘气的时间</span></div>',
            unsafe_allow_html=True,
        )
        timeline_html = []
        is_run_plan = any(keyword in plan["title"] for keyword in ("校园跑", "跑步", "晨跑", "夜跑"))
        if plan["schedule_blocks"]:
            for index, block in enumerate(plan["schedule_blocks"]):
                if is_run_plan:
                    note = "先热身，再按熟悉路线开跑" if index == 0 else "慢走降心率，做腿部拉伸"
                else:
                    note = "先完成可提交的主体内容" if index == 0 else "检查格式、引用和遗漏项"
                timeline_html.append(
                    f'<div class="timeline-item">'
                    f'<div class="timeline-time">{block["start"]}–{block["end"]}</div>'
                    f'<div class="timeline-rule"><span class="timeline-dot"></span></div>'
                    f'<div class="timeline-copy"><strong>{block["label"]}</strong><span>{note}</span></div>'
                    f'</div>'
                )
        else:
            timeline_html.append('<div class="small-meta">当前任务没有可用的时间窗口。</div>')
        st.markdown(f'<div class="panel">{"".join(timeline_html)}</div>', unsafe_allow_html=True)

        final_note = (
            f"{plan['deadline_text']} 前确认跑步记录已同步，结束后留 10 分钟拉伸。"
            if is_run_plan
            else f"{plan['deadline_text']} 前预留 10 分钟处理提交、命名或网络问题。"
        )
        st.markdown(
            f"""
            <div class="action-box" style="margin-top:14px;">
                <strong>别忘了</strong><br>
                {final_note}
            </div>
            """,
            unsafe_allow_html=True,
        )

with tab_canteen:
    st.markdown(
        f'<div class="section-heading"><h2>现在去哪儿吃</h2><span>{now:%H:%M} · 按平时人流估的</span></div>',
        unsafe_allow_html=True,
    )
    snapshot = canteen_snapshot(now)
    canteen_columns = st.columns(3)
    for card_index, (column, item) in enumerate(zip(canteen_columns, snapshot)):
        with column:
            st.markdown(
                f"""
                <div class="canteen-card canteen-{card_index}">
                    <div class="canteen-name">{html.escape(item['name'])}</div>
                    <div class="canteen-feature">{html.escape(item['feature'])} · 步行 {item['walk_minutes']} 分钟</div>
                    <div class="canteen-index">
                        <strong style="color:{item['color']};">{item['index']}</strong>
                        <span style="color:{item['color']};">{item['label']}</span>
                    </div>
                    <div class="bar-track">
                        <div class="bar-fill" style="width:{item['index']}%; background:{item['color']};"></div>
                    </div>
                    <div class="canteen-foot">
                        <span>预计等位</span>
                        <strong>{item['wait_minutes']} 分钟</strong>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.write("")
    st.markdown(
        f"""
        <div class="recommend-strip">
            <div class="lead">
                <div class="eyebrow">推荐用餐窗口</div>
                <h3>{best_time:%H:%M} 前往 {html.escape(current_best['name'])}</h3>
            </div>
            <div class="recommend-stat"><strong>{best_item['index']}</strong><span>预估拥挤指数</span></div>
            <div class="recommend-stat"><strong>{best_item['wait_minutes']} 分钟</strong><span>预计等位</span></div>
            <div class="recommend-stat"><strong>{max(0, current_best['wait_minutes'] - best_item['wait_minutes'])} 分钟</strong><span>可减少等待</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    future_rows = []
    for canteen_item in CANTEENS:
        for offset in range(0, 121, 10):
            moment = now + timedelta(minutes=offset)
            future_rows.append(
                {
                    "时间": moment.strftime("%H:%M"),
                    "食堂": canteen_item["name"],
                    "拥挤指数": crowd_at(canteen_item, moment)["index"],
                }
            )
    chart_data = pd.DataFrame(future_rows).pivot(index="时间", columns="食堂", values="拥挤指数")
    st.line_chart(chart_data, height=240, color=["#166C62", "#D97706", "#718AA0"])
    st.caption("曲线来自课堂演示用的时段估算模型；可替换为真实刷卡、排队或人工观测数据。")

with tab_tasks:
    st.markdown(
        '<div class="section-heading"><h2>这一周的事</h2><span>不用一次全做完</span></div>',
        unsafe_allow_html=True,
    )
    task_left, task_right = st.columns([1.35, 1], gap="large")
    with task_left:
        demo_tasks = [
            ("完成校园跑", "今天 15:00 · 高优先级", "#3159B7"),
            ("整理高数第三章错题", "明天 20:00 · 中优先级", "#DDA81D"),
            ("预约图书馆研讨间", "周六 10:00 · 低优先级", "#178B6B"),
        ]
        for title, meta, row_color in demo_tasks:
            st.markdown(
                f"""
                <div class="task-row" style="border-left-color:{row_color};">
                    <div class="task-row-title">{title}</div>
                    <div class="task-row-meta">{meta}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        st.checkbox("完成校园跑", value=False)
        st.checkbox("整理高数第三章错题", value=False)
        st.checkbox("预约图书馆研讨间", value=False)

    with task_right:
        st.markdown('<div class="section-heading"><h2>坐得住的时间</h2><span>分钟</span></div>', unsafe_allow_html=True)
        focus_data = pd.DataFrame(
            {
                "星期": ["周一", "周二", "周三", "周四", "周五"],
                "专注分钟": [65, 90, 45, 110, 80],
            }
        ).set_index("星期")
        st.bar_chart(focus_data, height=260, color="#166C62")

st.markdown(
    """
    <div class="footer-note">
        数据说明：食堂拥挤度、任务和试用反馈为课堂演示数据；实际使用时可接入校园数据源，并遵循学校的数据安全要求。
    </div>
    """,
    unsafe_allow_html=True,
)

