"""
OOAK Web Simulator — public preview of OOAK.
Register: from simulator_web import register_simulator; register_simulator(app)
"""
import csv
import hashlib
import hmac
import io
import os
import re
import time
import uuid
from datetime import datetime
from flask import request, jsonify, make_response, render_template_string, Response
import config
import mode
import sim_bridge
import demo_scripts


CHAT_HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>OOAK: try the WhatsApp marketplace before it launches</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="OOAK is a WhatsApp marketplace for Ghana. Try the practice version now and get early access.">
<meta name="theme-color" content="#008069">
<script>(function(){var t;try{t=localStorage.getItem("ooak-theme");}catch(e){}if(t!=="dark"&&t!=="light"){t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";}document.documentElement.setAttribute("data-theme",t);})();</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,700;12..96,800&amp;family=Figtree:wght@400;500;600;700&amp;display=swap" rel="stylesheet">
<style>
    :root {
        color-scheme: light;
        --ink: #111b21;
        --ink-2: #3b4a54;
        --muted: #667781;
        --brand: #008069;
        --brand-press: #006b58;
        --on-brand: #ffffff;
        --paper: #f0f2f5;
        --card: #ffffff;
        --chat-bg: #efeae2;
        --chat-dot: rgba(11, 20, 26, 0.055);
        --line: #d9dde0;
        --note-bg: #ffffff;
        --note-ink: #54656f;
        --head-bg: #008069;
        --gold: #25d366;
        --gold-press: #1fb957;
        --on-gold: #06301a;
        --leaf: #d9fdd3; --leaf-text: #111b21; --leaf-ink: #1f7a55;
        --sky: #d8ecf7; --sky-text: #0f2a3a; --sky-ink: #0d6ea8;
        --apricot: #fde8d4; --apricot-text: #3a1f0b; --apricot-ink: #a2501a;
        --demo-bg: #fff5c4; --demo-line: #ecd77c; --demo-track: #efe0a0;
        --danger: #c0341d;
        --focus: #1a73e8;
        --shadow: rgba(11, 20, 26, 0.45);
        --tick: #53bdeb;
        --display: "Bricolage Grotesque", "Figtree", system-ui, sans-serif;
    }
    :root[data-theme="dark"] {
        color-scheme: dark;
        --ink: #e9edef;
        --ink-2: #c1cad0;
        --muted: #8696a0;
        --brand: #00a884;
        --brand-press: #1fbf9d;
        --on-brand: #04211a;
        --paper: #111b21;
        --card: #202c33;
        --chat-bg: #0b141a;
        --chat-dot: rgba(255, 255, 255, 0.035);
        --line: #2f3b43;
        --note-bg: #182229;
        --note-ink: #8696a0;
        --head-bg: #202c33;
        --leaf: #005c4b; --leaf-text: #e9edef; --leaf-ink: #06cf9c;
        --sky: #1d3b4a; --sky-text: #e3f2fa; --sky-ink: #53bdeb;
        --apricot: #4a3320; --apricot-text: #ffe9d6; --apricot-ink: #ffa65c;
        --demo-bg: #2e2a14; --demo-line: #5a5120; --demo-track: #5a5120;
        --danger: #ff8f78;
        --focus: #53bdeb;
        --shadow: rgba(0, 0, 0, 0.7);
        --tick: #53bdeb;
    }
    *, *::before, *::after { box-sizing: border-box; }
    html { -webkit-text-size-adjust: 100%; }
    body { margin: 0; background: var(--paper); color: var(--ink);
           font: 16px/1.5 "Figtree", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
    [hidden] { display: none !important; }
    h1, h2, h3, p, ol { margin: 0; }
    button { font: inherit; color: inherit; cursor: pointer; }
    :focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
    .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }

    .btn { border: 0; border-radius: 999px; padding: 12px 22px; min-height: 46px; font-weight: 700; font-size: 16px; }
    .btn-gold { background: var(--gold); color: var(--on-gold); }
    .btn-gold:hover { background: var(--gold-press); }
    .btn-ink { background: var(--brand); color: var(--on-brand); }
    .btn-ink:hover { background: var(--brand-press); }
    .btn-quiet { background: transparent; color: var(--brand); border: 1.5px solid var(--brand); }
    .btn-quiet:hover { background: var(--brand); color: var(--on-brand); }
    .btn-small { padding: 8px 16px; min-height: 40px; font-size: 15px; }
    .btn:disabled { opacity: 0.55; cursor: not-allowed; }

    .topbar { max-width: 1180px; margin: 0 auto; padding: 16px 20px; display: flex; align-items: center;
              justify-content: space-between; gap: 12px; }
    .wordmark { font-family: var(--display); font-weight: 800; font-size: 26px; letter-spacing: -0.02em;
                display: flex; align-items: baseline; gap: 10px; }
    .wordmark span { font-family: "Figtree", system-ui, sans-serif; font-weight: 600; font-size: 14px;
                     color: var(--muted); letter-spacing: 0; }
    .top-actions { display: flex; align-items: center; gap: 8px; position: relative; }
    .menu-list { position: absolute; right: 0; top: calc(100% + 8px); z-index: 20; min-width: 230px;
                 background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 6px;
                 box-shadow: 0 16px 40px -16px rgba(29, 35, 88, 0.35); }
    .menu-list button { display: block; width: 100%; text-align: left; background: none; border: 0;
                        padding: 12px 14px; border-radius: 10px; font-size: 15px; font-weight: 600; }
    .menu-list button:hover { background: var(--paper); }

    .page { max-width: 1180px; margin: 0 auto; padding: 24px 20px 72px; display: grid;
            grid-template-columns: minmax(0, 1fr) 410px;
            grid-template-areas: "top sim" "below sim"; grid-template-rows: auto 1fr;
            column-gap: 64px; row-gap: 56px; align-items: start; }
    .intro { grid-area: top; }
    .sim { grid-area: sim; position: sticky; top: 16px; }
    .below { grid-area: below; display: grid; gap: 40px; }

    h1 { font-family: var(--display); font-weight: 800; font-size: clamp(36px, 5.2vw, 58px);
         line-height: 1.04; letter-spacing: -0.03em; max-width: 13em; text-wrap: balance; }
    .lede { font-size: 19px; color: var(--ink-2); max-width: 34em; margin-top: 18px; }
    .cta-row { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 28px; }
    .fine { font-size: 14px; color: var(--muted); margin-top: 14px; }

    h2 { font-family: var(--display); font-weight: 800; font-size: 26px; letter-spacing: -0.02em; line-height: 1.15; }
    .steps { list-style: none; padding: 0; margin: 20px 0 0; display: grid; gap: 20px; max-width: 34em; }
    .steps li { display: grid; grid-template-columns: 38px 1fr; gap: 14px; align-items: start; }
    .step-n { width: 38px; height: 38px; border-radius: 50%; background: var(--brand); color: var(--on-brand);
              display: grid; place-items: center; font-family: var(--display); font-weight: 800; font-size: 18px; }
    .steps h3 { font-family: var(--display); font-size: 19px; font-weight: 700; line-height: 1.25; }
    .steps p { color: var(--ink-2); margin-top: 2px; }

    .waitlist { background: var(--card); border: 1px solid var(--line); border-radius: 20px; padding: 24px; max-width: 34em; }
    .waitlist p.sub { color: var(--ink-2); margin-top: 6px; }
    .waitlist label { display: block; font-weight: 700; margin: 18px 0 6px; }
    .wait-row { display: flex; gap: 10px; flex-wrap: wrap; }
    .wait-row input { flex: 1 1 200px; min-width: 0; border: 1.5px solid var(--line); background: var(--paper);
                      border-radius: 14px; padding: 12px 14px; font: inherit; font-size: 16px; color: var(--ink); min-height: 48px; }
    .wait-row input:focus { border-color: var(--ink); }
    .hp { position: absolute; left: -9999px; width: 1px; height: 1px; opacity: 0; }
    .form-msg { margin-top: 10px; font-size: 15px; min-height: 22px; }
    .form-msg.error { color: var(--danger); font-weight: 600; }
    .waitlist .fine { margin-top: 6px; }
    .joined { display: grid; gap: 6px; }
    .joined h2 { font-size: 24px; }

    .phone { background: var(--card); border: 1px solid var(--line); border-radius: 30px; overflow: hidden;
             height: min(720px, calc(100dvh - 32px)); min-height: 520px; display: flex; flex-direction: column;
             box-shadow: 0 34px 60px -34px var(--shadow); }
    .phone-head { background: var(--head-bg); color: #fff; padding: 14px 18px; display: flex; align-items: center; gap: 12px; flex: none; }
    .avatar { width: 42px; height: 42px; border-radius: 50%; background: var(--gold); color: var(--on-gold);
              display: grid; place-items: center; font-family: var(--display); font-weight: 800; font-size: 20px; flex: none; }
    .phone-head strong { display: block; font-family: var(--display); font-size: 18px; line-height: 1.2; }
    .phone-head span { display: block; font-size: 14px; color: rgba(255, 255, 255, 0.8); }

    .roles { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; padding: 10px 14px 0; background: var(--card); flex: none; }
    .roles-label { font-size: 14px; font-weight: 600; color: var(--ink-2); margin-right: 4px; }
    .seg { border: 1.5px solid var(--line); background: var(--card); border-radius: 999px; padding: 6px 16px;
           min-height: 40px; font-weight: 600; font-size: 15px; }
    .seg:hover { border-color: var(--ink); }
    .seg[aria-pressed="true"] { background: var(--brand); border-color: var(--brand); color: var(--on-brand); }
    .role-hint { padding: 6px 16px 10px; font-size: 14px; color: var(--ink-2); background: var(--card);
                 border-bottom: 1px solid var(--line); flex: none; }

    .demobar { display: flex; align-items: center; gap: 8px; padding: 10px 14px; background: var(--demo-bg);
               border-bottom: 1px solid var(--demo-line); font-size: 14px; font-weight: 600; flex: none; }
    .demobar .bar { flex: 1; height: 6px; background: var(--demo-track); border-radius: 3px; overflow: hidden; min-width: 30px; }
    .demobar .bar i { display: block; height: 100%; width: 0; background: var(--brand); transition: width 0.3s; }
    .mini { border: 1.5px solid var(--brand); color: var(--brand); background: transparent; border-radius: 999px; padding: 4px 12px;
            min-height: 36px; font-weight: 700; font-size: 14px; white-space: nowrap; }
    .mini:hover, .mini[aria-pressed="true"] { background: var(--brand); color: var(--on-brand); }

    .chat { flex: 1; overflow-y: auto; padding: 14px 14px 18px; background-color: var(--chat-bg);
            background-image: radial-gradient(var(--chat-dot) 1.2px, transparent 1.5px); background-size: 20px 20px;
            min-height: 0; display: flex; flex-direction: column; overscroll-behavior: contain;
            scroll-behavior: auto; }
    .msg { display: flex; flex-direction: column; max-width: 84%; margin-top: 4px; animation: in 0.18s ease-out; }
    .msg.newgroup { margin-top: 14px; }
    .msg.mine { align-self: flex-end; align-items: flex-end; }
    .msg.theirs { align-self: flex-start; align-items: flex-start; }
    @keyframes in { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }

    .who { font-size: 13px; font-weight: 700; margin: 0 8px 3px; color: var(--ink-2); }
    .s-buyer .who { color: var(--leaf-ink); }
    .s-seller .who { color: var(--sky-ink); }
    .s-admin .who { color: var(--apricot-ink); }

    /* Bubble: inline timestamp */
    .bubble { position: relative; padding: 7px 12px 7px 14px; border-radius: 8px; font-size: 16px; line-height: 1.4;
              white-space: pre-wrap; overflow-wrap: anywhere; }
    .bubble .meta-row { font-size: 11px; color: var(--muted); white-space: nowrap; float: right;
                        margin: 8px 0 0 10px; line-height: 1; opacity: 0.75; display: inline-flex; align-items: center; gap: 3px; }
    .bubble .meta-row .tick { color: var(--tick); font-size: 13px; }
    .s-buyer .bubble .meta-row,
    .s-seller .bubble .meta-row,
    .s-admin .bubble .meta-row { color: rgba(0,0,0,0.45); }
    :root[data-theme="dark"] .s-buyer .bubble .meta-row,
    :root[data-theme="dark"] .s-seller .bubble .meta-row,
    :root[data-theme="dark"] .s-admin .bubble .meta-row { color: rgba(255,255,255,0.65); }

    .mine .bubble { border-top-right-radius: 3px; }
    .theirs .bubble { border-top-left-radius: 3px; }

    .s-buyer .bubble { background: var(--leaf); color: var(--leaf-text); }
    .s-seller .bubble { background: var(--sky); color: var(--sky-text); }
    .s-admin .bubble { background: var(--apricot); color: var(--apricot-text); }
    .s-bot .bubble { background: var(--card); border: 1px solid var(--line); }

    .note { align-self: center; text-align: center; font-size: 14px; color: var(--note-ink); background: var(--note-bg);
            border-radius: 999px; padding: 6px 14px; margin: 14px auto 4px; max-width: 92%;
            box-shadow: 0 1px 1px rgba(0,0,0,0.05); }

    .typing { align-self: flex-start; display: flex; gap: 4px; background: var(--card); border: 1px solid var(--line);
              border-radius: 3px 12px 12px 12px; padding: 13px 14px; margin-top: 8px; }
    .typing i { width: 7px; height: 7px; border-radius: 50%; background: var(--muted); animation: blink 1.2s infinite; }
    .typing i:nth-child(2) { animation-delay: 0.15s; }
    .typing i:nth-child(3) { animation-delay: 0.3s; }
    @keyframes blink { 0%, 60%, 100% { opacity: 0.3; } 30% { opacity: 1; } }

    .starter { align-self: stretch; background: var(--card); border: 1px solid var(--line); border-radius: 18px;
               padding: 16px; margin-top: 16px; display: grid; gap: 10px; }
    .starter h3 { font-family: var(--display); font-size: 18px; font-weight: 700; }
    .starter p { color: var(--ink-2); font-size: 15px; }
    .opt { text-align: left; border: 1.5px solid var(--line); background: var(--card); border-radius: 14px;
           padding: 12px 14px; display: grid; gap: 2px; }
    .opt:hover { border-color: var(--ink); }
    .opt strong { font-size: 16px; }
    .opt span { font-size: 14px; color: var(--ink-2); }
    .opt.primary { background: var(--gold); border-color: var(--gold); color: var(--on-gold); }
    .opt.primary span { color: #0b4a28; }
    .opt.primary:hover { background: var(--gold-press); border-color: var(--gold-press); }

    .chips { display: flex; gap: 8px; overflow-x: auto; padding: 10px 14px; border-top: 1px solid var(--line);
             background: var(--card); scrollbar-width: none; flex: none; }
    .chips::-webkit-scrollbar { display: none; }
    .chip { flex: none; border: 1px solid var(--line); background: var(--card); border-radius: 999px; padding: 8px 14px;
            min-height: 40px; font-size: 15px; font-weight: 600; white-space: nowrap; }
    .chip:hover:not(:disabled) { border-color: var(--ink); }
    .chip:disabled { opacity: 0.5; cursor: not-allowed; }

    .composer { display: flex; gap: 8px; padding: 4px 14px 14px; background: var(--card); flex: none; }
    .composer input { flex: 1; min-width: 0; border: 1.5px solid var(--line); background: var(--paper); border-radius: 14px;
                      padding: 12px 14px; font: inherit; font-size: 16px; color: var(--ink); min-height: 48px; }
    .composer input:focus { border-color: var(--ink); }
    .composer input:disabled { opacity: 0.6; }

    dialog { border: 0; border-radius: 24px; padding: 0; max-height: 88dvh; overflow-y: auto; background: var(--card);
             width: calc(100% - 32px); max-width: 460px; color: var(--ink);
             box-shadow: 0 30px 80px -20px rgba(10, 14, 50, 0.6); }
    dialog::backdrop { background: rgba(20, 24, 60, 0.55); }
    .sheet { padding: 24px; display: grid; gap: 12px; }
    .sheet h2 { font-size: 24px; }
    .sheet p { color: var(--ink-2); }
    .scenarios { display: grid; gap: 10px; margin: 6px 0 4px; }
    .scenarios .opt { padding: 14px 16px; }
    .scenarios .opt span { font-size: 15px; }

    footer.site { max-width: 1180px; margin: 0 auto; padding: 24px 20px; font-size: 13px; color: var(--muted);
                  text-align: center; }
    footer.site a { color: var(--muted); text-decoration: none; }
    footer.site a:hover { color: var(--brand); }

    @media (max-width: 899px) {
        .page { grid-template-columns: minmax(0, 1fr); grid-template-areas: "top" "sim" "below";
                grid-template-rows: auto; row-gap: 32px; padding: 8px 16px 56px; }
        .sim { position: static; }
        .phone { height: min(680px, calc(100dvh - 24px)); border-radius: 26px; }
        .topbar { padding: 12px 16px; }
        .lede { font-size: 18px; }
        .msg { max-width: 90%; }
        dialog { margin: auto auto 0; width: 100%; max-width: none; border-radius: 24px 24px 0 0; }
    }
    @media (max-width: 420px) {
        .wordmark span { display: none; }
    }
    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { animation: none !important; transition: none !important; }
    }
</style>
</head>
<body>

<header class="topbar">
    <div class="wordmark">OOAK <span>Simulator</span></div>
    <div class="top-actions">
        <button class="btn btn-ink btn-small" id="topJoin" type="button">Get early access</button>
        <button class="btn btn-quiet btn-small" id="menuBtn" type="button" aria-expanded="false" aria-controls="menuList">More</button>
        <div class="menu-list" id="menuList" hidden>
            <button type="button" data-act="theme" id="themeItem">Switch to dark mode</button>
            <button type="button" data-act="save">Save this conversation</button>
            <button type="button" data-act="clear">Clear the messages</button>
            <button type="button" data-act="reset">Start over with a new test account</button>
        </div>
    </div>
</header>

<main class="page">

    <section class="intro">
        <h1>Ask for what you need. Sellers compete to get it to you.</h1>
        <p class="lede">OOAK is a WhatsApp marketplace for Ghana. Send a request, verified sellers race to answer, and you decide whether to accept the offer.</p>
        <div class="cta-row">
            <button class="btn btn-gold" id="heroDemo" type="button">Watch a demo</button>
            <button class="btn btn-quiet" id="heroTry" type="button">Try it yourself</button>
        </div>
        <p class="fine">Practice mode. No signup needed, and nothing real is bought or sold.</p>
    </section>

    <section class="sim" id="sim" aria-label="OOAK practice chat">
        <div class="phone">
            <div class="phone-head">
                <div class="avatar" aria-hidden="true">O</div>
                <div>
                    <strong>OOAK</strong>
                    <span>Practice mode. No real orders.</span>
                </div>
            </div>

            <div class="roles" role="group" aria-label="Choose how you want to try OOAK">
                <span class="roles-label">Try it as</span>
                <button class="seg" type="button" data-role="buyer" aria-pressed="true">Buyer</button>
                <button class="seg" type="button" data-role="seller" aria-pressed="false">Seller</button>
            </div>
            <p class="role-hint" id="roleHint"></p>

            <div class="demobar" id="demoBar" hidden>
                <span id="demoLabel">Demo</span>
                <div class="bar" aria-hidden="true"><i id="barFill"></i></div>
                <button class="mini" id="speedBtn" type="button" aria-label="Change demo speed">Speed 1x</button>
                <button class="mini" id="stopBtn" type="button">Stop</button>
            </div>

            <div class="chat" id="chat" role="log" aria-live="polite" aria-label="Conversation"></div>

            <div class="chips" id="chips" aria-label="Suggested messages"></div>

            <form class="composer" id="composer" autocomplete="off">
                <label class="sr" for="input">Your message</label>
                <input type="text" id="input" placeholder="Type a message" enterkeyhint="send" autocomplete="off">
                <button class="btn btn-gold" id="sendBtn" type="submit">Send</button>
            </form>
        </div>
    </section>

    <div class="below">
        <section aria-labelledby="howTitle">
            <h2 id="howTitle">How OOAK works</h2>
            <ol class="steps">
                <li>
                    <span class="step-n" aria-hidden="true">1</span>
                    <div><h3>Send a request</h3><p>Tell OOAK on WhatsApp what item you're looking for.</p></div>
                </li>
                <li>
                    <span class="step-n" aria-hidden="true">2</span>
                    <div><h3>Sellers compete</h3><p>Our team approves your request, then verified sellers race to send an offer.</p></div>
                </li>
                <li>
                    <span class="step-n" aria-hidden="true">3</span>
                    <div><h3>Accept or decline</h3><p>The winning offer comes to you. Accept it and pay with Mobile Money, or decline.</p></div>
                </li>
            </ol>
        </section>

        <section class="waitlist" id="waitlist" aria-labelledby="waitTitle">
            <div id="waitBody">
                <h2 id="waitTitle">Get early access</h2>
                <p class="sub">Leave your WhatsApp number and we'll message you the day OOAK opens.</p>
                <form id="waitForm" novalidate>
                    <label for="waNumber">WhatsApp number</label>
                    <div class="wait-row">
                        <input id="waNumber" name="number" type="tel" inputmode="tel" autocomplete="tel" placeholder="024 123 4567">
                        <button class="btn btn-gold" id="waBtn" type="submit">Join the waitlist</button>
                    </div>
                    <input class="hp" id="waHp" name="company" type="text" tabindex="-1" autocomplete="off" aria-hidden="true">
                    <p class="form-msg" id="waMsg" role="status"></p>
                    <p class="fine">We only use your number to tell you when OOAK launches.</p>
                </form>
            </div>
        </section>
    </div>
</main>

<footer class="site">
    <p>Made in Ghana 🇬🇭 · <a href="/sim/admin">Team login</a></p>
</footer>

<dialog id="demoDialog" aria-labelledby="demoTitle">
    <div class="sheet">
        <h2 id="demoTitle">Pick a demo</h2>
        <p>Watch a deal play out in the chat. You can stop it any time.</p>
        <div class="scenarios" id="scenarioList"></div>
        <button class="btn btn-quiet" id="demoClose" type="button">Close</button>
    </div>
</dialog>

<noscript><p style="padding:16px">The OOAK simulator needs JavaScript to run.</p></noscript>

<script>
(function () {
    'use strict';

    const $ = (id) => document.getElementById(id);
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const coarse = matchMedia('(pointer: coarse)').matches;

    const chat = $('chat');
    const input = $('input');
    const sendBtn = $('sendBtn');
    const chipsEl = $('chips');
    const demoDialog = $('demoDialog');

    let role = 'buyer';
    let busy = false;
    let demoRunning = false;
    let demoStop = false;
    const SPEEDS = [0.5, 1, 2];
    let speedIdx = 1;
    let demoSpeed = 1;
    let lastSender = null;
    const transcript = [];

    function clock() {
        return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }

    function esc(t) {
        return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    function fmt(t) {
        return esc(t)
            .replace(/(^|[\s(])\*([^*\n]+)\*(?=$|[\s).,!?:;])/g, '$1<strong>$2</strong>')
            .replace(/(^|[\s(])_([^_\n]+)_(?=$|[\s).,!?:;])/g, '$1<em>$2</em>');
    }

    function scrollDown() {
        chat.scrollTop = chat.scrollHeight;
    }

    function keepPhoneInView() {
        if (!coarse) return;
        const r = $('sim').getBoundingClientRect();
        if (r.top < 0 || r.bottom > window.innerHeight + 40) {
            const target = window.scrollY + r.top - 16;
            window.scrollTo({ top: target, behavior: 'auto' });
        }
    }

    async function api(path, body) {
        const res = await fetch(path, {
            method: body === undefined ? 'GET' : 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: body === undefined ? undefined : JSON.stringify(body)
        });
        if (res.status === 403) throw new Error('auth');
        if (!res.ok) throw new Error('http');
        return res.json();
    }

    function errText(e) {
        return e && e.message === 'auth'
            ? "Your session has expired. Refresh the page to keep going."
            : "Couldn't reach OOAK. Check your connection and try again.";
    }

    const DEMO_LABEL = { buyer: 'Buyer', seller: 'Seller', admin: 'OOAK team', bot: 'OOAK bot' };

    function labelFor(sender, demo) {
        if (demo) return DEMO_LABEL[sender];
        if (sender === 'seller') return 'You as a seller';
        if (sender === 'admin') return 'You as the OOAK team';
        return null;
    }

    function addMsg(sender, text, o) {
        o = o || {};
        const wrap = document.createElement('div');
        const newGroup = sender !== lastSender;
        wrap.className = 'msg s-' + sender + ' ' + (o.mine ? 'mine' : 'theirs') + (newGroup ? ' newgroup' : '');

        const label = newGroup ? labelFor(sender, o.demo) : null;
        if (label) {
            const who = document.createElement('div');
            who.className = 'who';
            who.textContent = label;
            wrap.appendChild(who);
        }

        const bubble = document.createElement('div');
        bubble.className = 'bubble';

        const txt = document.createElement('span');
        txt.className = 'txt';
        txt.innerHTML = fmt(text) + ' ';
        bubble.appendChild(txt);

        const meta = document.createElement('span');
        meta.className = 'meta-row';
        const timeEl = document.createElement('span');
        timeEl.textContent = clock();
        meta.appendChild(timeEl);
        if (o.mine) {
            const tick = document.createElement('span');
            tick.className = 'tick';
            tick.textContent = '✓✓';
            meta.appendChild(tick);
        }
        bubble.appendChild(meta);

        wrap.appendChild(bubble);
        chat.appendChild(wrap);
        lastSender = sender;
        scrollDown();
        transcript.push({ role: sender, text: text, time: clock() });

        if (demoRunning) keepPhoneInView();
    }

    function addNote(text) {
        const n = document.createElement('div');
        n.className = 'note';
        n.textContent = text;
        chat.appendChild(n);
        lastSender = null;
        scrollDown();
    }

    function showTyping() {
        if ($('typing')) return;
        const t = document.createElement('div');
        t.id = 'typing';
        t.className = 'typing';
        t.setAttribute('aria-hidden', 'true');
        t.innerHTML = '<i></i><i></i><i></i>';
        chat.appendChild(t);
        scrollDown();
    }

    function hideTyping() {
        const t = $('typing');
        if (t) t.remove();
    }

    function removeStarter() {
        const s = $('starter');
        if (s) s.remove();
    }

    function showStarter() {
        removeStarter();
        const s = document.createElement('div');
        s.id = 'starter';
        s.className = 'starter';
        s.innerHTML =
            '<h3>Not sure where to start?</h3>' +
            '<button type="button" class="opt primary" data-go="demo"><strong>Watch a demo</strong><span>See a full deal play out, step by step</span></button>' +
            '<button type="button" class="opt" data-go="hi"><strong>Say hi to the bot</strong><span>Start a request yourself</span></button>' +
            '<button type="button" class="opt" data-go="scope"><strong>What can I ask for?</strong><span>See what OOAK covers</span></button>';
        s.addEventListener('click', (e) => {
            const b = e.target.closest('button');
            if (!b) return;
            const go = b.dataset.go;
            if (go === 'demo') openDemo();
            else send(go);
        });
        chat.appendChild(s);
        scrollDown();
    }

    function showEndCta() {
        const c = document.createElement('div');
        c.className = 'starter';
        c.innerHTML =
            '<h3>That was a practice run</h3>' +
            '<p>The real OOAK is coming to WhatsApp in Ghana. Get a message the day it opens.</p>' +
            '<button type="button" class="btn btn-gold" data-go="join">Get early access</button>' +
            '<button type="button" class="btn btn-quiet" data-go="demo">Watch another demo</button>';
        c.addEventListener('click', (e) => {
            const b = e.target.closest('button');
            if (!b) return;
            if (b.dataset.go === 'join') goJoin();
            else openDemo();
        });
        chat.appendChild(c);
        lastSender = null;
        scrollDown();
    }

    const ROLE_HINT = {
        buyer: 'Ask for items, as a customer would.',
        seller: 'Answer requests with offers, as a seller would.'
    };

    const CHIPS = {
    buyer: [['Say hi', 'hi'], ['Show menu', 'menu'], ['My orders', 'my orders'],
            ['What can I ask for?', 'whatcanibuy'], ['Scope', 'scope'],
            ['Policies', 'policies'], ['My profile', 'profile']],
    seller: [['Show menu', 'menu'], ['My offers', 'my offers'], ['My deals', 'my deals'],
             ['Stats', 'stats'], ['Pause', 'pause'], ['Resume', 'resume']]
};

    function renderChips() {
        chipsEl.innerHTML = '';
        (CHIPS[role] || []).forEach((c) => {
            const b = document.createElement('button');
            b.type = 'button';
            b.className = 'chip';
            b.textContent = c[0];
            b.title = 'Sends: ' + c[1];
            b.disabled = busy || demoRunning;
            b.addEventListener('click', () => send(c[1]));
            chipsEl.appendChild(b);
        });
    }

    function refreshLock() {
        sendBtn.disabled = busy || demoRunning;
        input.disabled = demoRunning;
        input.placeholder = demoRunning ? 'Demo playing. Press Stop to type.' : 'Type a message';
        chipsEl.querySelectorAll('.chip').forEach((b) => { b.disabled = busy || demoRunning; });
        document.querySelectorAll('.seg[data-role]').forEach((b) => { b.disabled = demoRunning; });
    }

    function setRole(r, silent) {
        role = r;
        document.querySelectorAll('.seg[data-role]').forEach((b) => {
            b.setAttribute('aria-pressed', String(b.dataset.role === r));
        });
        $('roleHint').textContent = ROLE_HINT[r];
        renderChips();
        refreshLock();
        if (!silent) addNote('You are now trying OOAK as a ' + r + '.');
    }

    async function adminLogin(code) {
        try {
            const res = await fetch('/sim/admin/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ command: 'login ' + code })
            });
            const d = await res.json().catch(() => ({}));
            if (res.ok && d.ok) { location.href = '/sim/admin'; return; }
            addNote(d.error || 'Command not recognized.');
        } catch (e) {
            addNote(errText(e));
        }
    }

    async function send(text) {
        const fromInput = text === undefined;
        text = (fromInput ? input.value : text).trim();
        if (!text || busy || demoRunning) return;
        if (fromInput && /^\/admin(\s|$)/i.test(text)) {
            input.value = '';
            adminLogin(text.replace(/^\/admin\s*/i, ''));
            return;
        }
        if (fromInput) input.value = '';
        removeStarter();
        addMsg(role, text, { mine: true });

        busy = true;
        refreshLock();
        showTyping();
        try {
            const data = await api('/sim/msg', { message: text, role: role });
            await sleep(350);
            hideTyping();
            const replies = data.replies || [];
            if (!replies.length) addNote("The bot didn't reply to that. Try one of the suggestions below.");
            for (const r of replies) {
                addMsg('bot', r);
                await sleep(250);
            }
        } catch (e) {
            hideTyping();
            addNote(errText(e));
        }
        busy = false;
        refreshLock();
        if (!coarse) input.focus();
    }

    async function openDemo() {
        if (demoRunning || demoDialog.open) return;
        demoDialog.showModal();
        loadScenarios();
    }

    async function loadScenarios() {
        const list = $('scenarioList');
        list.innerHTML = '<p>Loading demos...</p>';
        try {
            const data = await api('/sim/demos');
            const scenarios = data.scenarios || [];
            list.innerHTML = '';
            if (!scenarios.length) {
                list.innerHTML = '<p>No demos are available yet. Check back soon.</p>';
                return;
            }
            scenarios.forEach((s) => {
                const b = document.createElement('button');
                b.type = 'button';
                b.className = 'opt';
                const n = document.createElement('strong');
                n.textContent = s.name;
                const d = document.createElement('span');
                d.textContent = s.description || '';
                b.appendChild(n);
                b.appendChild(d);
                b.addEventListener('click', () => runDemo(s.id));
                list.appendChild(b);
            });
        } catch (e) {
            list.innerHTML = '';
            const p = document.createElement('p');
            p.textContent = "Couldn't load the demos. Check your connection and try again.";
            const retry = document.createElement('button');
            retry.type = 'button';
            retry.className = 'btn btn-gold';
            retry.textContent = 'Try again';
            retry.addEventListener('click', loadScenarios);
            list.appendChild(p);
            list.appendChild(retry);
        }
    }

    async function wait(ms) {
        const end = Date.now() + ms;
        while (Date.now() < end && !demoStop) {
            await sleep(Math.min(100, Math.max(0, end - Date.now())));
        }
    }

    async function typeInto(text) {
        input.value = '';
        const total = Math.min(1600, 250 + text.length * 35) / demoSpeed;
        const step = Math.max(15, total / Math.max(1, text.length));
        for (let i = 1; i <= text.length && !demoStop; i++) {
            input.value = text.slice(0, i);
            await sleep(step);
        }
        if (!demoStop) await wait(250 / demoSpeed);
        input.value = '';
    }

    function readTime(text) {
        return Math.min(5000, 1200 + String(text || '').length * 30);
    }

    async function runDemo(id) {
        demoDialog.close();
        if (document.activeElement) document.activeElement.blur();
        if (demoRunning) return;
        demoRunning = true;
        demoStop = false;
        removeStarter();
        refreshLock();
        $('demoBar').hidden = false;
        if (coarse) keepPhoneInView();
        $('demoLabel').textContent = 'Getting the demo ready';
        $('barFill').style.width = '0%';
        addNote('Demo started. Sit back and watch.');
        showTyping();
        let finished = false;
        try {
            const data = await api('/sim/demo/' + encodeURIComponent(id), {});
            hideTyping();
            const list = data.messages || [];
            for (let i = 0; i < list.length; i++) {
                if (demoStop) break;
                const m = list[i];
                const gap = i === 0 ? 800 : Math.max(m.delay || 0, readTime(list[i - 1].text));
                await wait(gap / demoSpeed);
                if (demoStop) break;
                if (m.role === 'bot') {
                    showTyping();
                    await wait(900 / demoSpeed);
                    hideTyping();
                    if (demoStop) break;
                } else {
                    await typeInto(m.text);
                    if (demoStop) break;
                }
                addMsg(m.role, m.text, { mine: m.role === 'buyer' || m.role === 'admin', demo: true });
                $('demoLabel').textContent = 'Demo ' + (i + 1) + ' of ' + list.length;
                $('barFill').style.width = Math.round(((i + 1) / list.length) * 100) + '%';
            }
            finished = !demoStop;
        } catch (e) {
            hideTyping();
            addNote(errText(e));
        }
        hideTyping();
        if (finished) {
            addNote('Demo finished.');
            showEndCta();
        } else if (demoStop) {
            addNote('Demo stopped.');
        }
        demoRunning = false;
        demoStop = false;
        input.value = '';
        $('demoBar').hidden = true;
        refreshLock();
    }

    function clearChat() {
        chat.innerHTML = '';
        transcript.length = 0;
        lastSender = null;
        addNote('Messages cleared.');
        showStarter();
    }

    function saveChat() {
        if (!transcript.length) { addNote('Nothing to save yet.'); return; }
        const label = { buyer: 'BUYER', seller: 'SELLER', admin: 'TEAM', bot: 'BOT' };
        const text = transcript.map((m) => '[' + m.time + '] ' + label[m.role] + ': ' + m.text).join('\n');
        const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
        const a = document.createElement('a');
        a.href = url;
        a.download = 'ooak-conversation-' + new Date().toISOString().slice(0, 10) + '.txt';
        a.click();
        URL.revokeObjectURL(url);
    }

    async function startOver() {
        if (!confirm('Start over? This clears the chat and gives you a fresh test account.')) return;
        demoStop = true;
        try {
            await api('/sim/reset', {});
            location.reload();
        } catch (e) {
            addNote(errText(e));
        }
    }

    const menuBtn = $('menuBtn');
    const menuList = $('menuList');
    function toggleMenu(open) {
        const o = open === undefined ? menuList.hidden : open;
        menuList.hidden = !o;
        menuBtn.setAttribute('aria-expanded', String(o));
    }
    menuBtn.addEventListener('click', (e) => { e.stopPropagation(); toggleMenu(); });
    document.addEventListener('click', (e) => {
        if (!menuList.hidden && !menuList.contains(e.target)) toggleMenu(false);
    });
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && !menuList.hidden) { toggleMenu(false); menuBtn.focus(); }
    });
    menuList.addEventListener('click', (e) => {
        const b = e.target.closest('button');
        if (!b) return;
        toggleMenu(false);
        const acts = { theme: toggleTheme, save: saveChat, clear: clearChat, reset: startOver };
        acts[b.dataset.act]();
    });

    function applyTheme(t, save) {
        const dark = t === 'dark';
        document.documentElement.setAttribute('data-theme', t);
        $('themeItem').textContent = dark ? 'Switch to light mode' : 'Switch to dark mode';
        document.querySelector('meta[name="theme-color"]').setAttribute('content', dark ? '#202c33' : '#008069');
        if (save) { try { localStorage.setItem('ooak-theme', t); } catch (e) {} }
    }

    function toggleTheme() {
        applyTheme(document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark', true);
    }

    function goJoin() {
        $('waitlist').scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'center' });
        setTimeout(() => $('waNumber').focus({ preventScroll: true }), 350);
    }

    function goTry() {
        $('sim').scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
        if (!coarse) setTimeout(() => input.focus({ preventScroll: true }), 350);
    }

    const waMsg = $('waMsg');
    $('waitForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const number = $('waNumber').value.trim();
        waMsg.className = 'form-msg';
        if (!number) {
            waMsg.textContent = 'Enter your WhatsApp number to join.';
            waMsg.classList.add('error');
            $('waNumber').focus();
            return;
        }
        const btn = $('waBtn');
        btn.disabled = true;
        btn.textContent = 'Joining...';
        waMsg.textContent = '';
        try {
            const res = await fetch('/sim/waitlist', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ number: number, company: $('waHp').value })
            });
            const data = await res.json().catch(() => ({}));
            if (res.ok) {
                $('waitBody').innerHTML =
                    '<div class="joined"><h2>You are on the list</h2>' +
                    '<p class="sub">We will message you on WhatsApp the day OOAK opens. Keep trying the simulator in the meantime.</p></div>';
                return;
            }
            waMsg.textContent = data.error || 'Something went wrong. Please try again.';
            waMsg.classList.add('error');
        } catch (err) {
            waMsg.textContent = "Couldn't connect. Check your connection and try again.";
            waMsg.classList.add('error');
        }
        btn.disabled = false;
        btn.textContent = 'Join the waitlist';
    });

    $('composer').addEventListener('submit', (e) => { e.preventDefault(); send(); });
    sendBtn.addEventListener('mousedown', (e) => e.preventDefault());
    document.querySelectorAll('.seg[data-role]').forEach((b) => {
        b.addEventListener('click', () => { if (b.dataset.role !== role) setRole(b.dataset.role); });
    });
    $('heroDemo').addEventListener('click', openDemo);
    $('heroTry').addEventListener('click', goTry);
    $('topJoin').addEventListener('click', goJoin);
    $('demoClose').addEventListener('click', () => demoDialog.close());
    demoDialog.addEventListener('click', (e) => { if (e.target === demoDialog) demoDialog.close(); });
    $('stopBtn').addEventListener('click', () => { demoStop = true; });
    $('speedBtn').addEventListener('click', () => {
        speedIdx = (speedIdx + 1) % SPEEDS.length;
        demoSpeed = SPEEDS[speedIdx];
        $('speedBtn').textContent = 'Speed ' + demoSpeed + 'x';
    });

    applyTheme(document.documentElement.getAttribute('data-theme') || 'light', false);
    setRole('buyer', true);
    addMsg('bot', "Hi! I'm the OOAK bot. This is a practice version, so nothing you do here is real.\n\nSay hi to begin, or watch a demo to see a full deal.");
    showStarter();
})();
</script>
</body>
</html>
"""


ADMIN_HEAD = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<meta name="theme-color" content="#008069">
<title>__TITLE__</title>
<script>(function(){var t;try{t=localStorage.getItem("ooak-theme");}catch(e){}if(t!=="dark"&&t!=="light"){t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";}document.documentElement.setAttribute("data-theme",t);})();</script>
<style>
    :root { color-scheme: light; --ink: #111b21; --ink-2: #3b4a54; --muted: #566771; --brand: #008069; --brand-press: #006b58;
            --on-brand: #fff; --paper: #f0f2f5; --card: #fff; --line: #d9dde0; --chat-bg: #efeae2; --danger: #c0341d;
            --ok: #1f7a55; --focus: #1a73e8; --head: #008069; --green: #25d366; --on-green: #06301a; }
    :root[data-theme="dark"] { color-scheme: dark; --ink: #e9edef; --ink-2: #c1cad0; --muted: #8696a0; --brand: #00a884;
            --brand-press: #1fbf9d; --on-brand: #04211a; --paper: #111b21; --card: #202c33; --line: #2f3b43; --chat-bg: #0b141a;
            --danger: #ff8f78; --ok: #06cf9c; --focus: #53bdeb; --head: #202c33; }
    *, *::before, *::after { box-sizing: border-box; }
    body { margin: 0; background: var(--paper); color: var(--ink); font: 16px/1.5 "Figtree", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
    [hidden] { display: none !important; }
    h1, h2, p { margin: 0; }
    button, input { font: inherit; color: inherit; }
    button { cursor: pointer; }
    :focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
    .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
    .wrap { max-width: 1100px; margin: 0 auto; padding: 0 20px; }
    .btn { border: 0; border-radius: 999px; padding: 10px 20px; min-height: 44px; font-weight: 700; background: var(--green); color: var(--on-green); }
    .btn:hover { filter: brightness(0.95); }
    .btn:disabled { opacity: 0.55; cursor: not-allowed; }
    .btn.ghost { background: transparent; color: #fff; border: 1.5px solid rgba(255, 255, 255, 0.7); }
    .btn.ghost:hover { background: rgba(255, 255, 255, 0.15); }
    .btn.quiet { background: transparent; color: var(--brand); border: 1.5px solid var(--brand); }
    .btn.quiet:hover { background: var(--brand); color: var(--on-brand); }
    .btn.quiet[aria-pressed="true"] { background: var(--brand); color: var(--on-brand); }

    .bar { background: var(--head); color: #fff; }
    .bar-in { display: flex; align-items: center; gap: 12px; padding-top: 14px; padding-bottom: 14px; }
    .bar strong { font-size: 20px; letter-spacing: -0.01em; }
    .who { font-size: 14px; background: rgba(255, 255, 255, 0.18); padding: 2px 10px; border-radius: 999px; }
    .sp { flex: 1; }

    main.wrap { display: grid; gap: 20px; padding-top: 24px; padding-bottom: 56px; }
    .card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 18px; display: grid; gap: 12px; }
    h2 { font-size: 20px; letter-spacing: -0.01em; }
    .sub { color: var(--ink-2); font-size: 15px; }
    .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; }
    .stat { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 14px 16px; }
    .stat b { display: block; font-size: 28px; line-height: 1.15; }
    .stat span { color: var(--ink-2); font-size: 15px; }
    .warn { background: #ffeecd; color: #54401a; border-radius: 10px; padding: 10px 14px; font-size: 15px; margin-top: 12px; }

    .log { height: 360px; overflow-y: auto; background: var(--chat-bg); border-radius: 12px; padding: 12px;
           font: 14px/1.5 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
    .cmd { color: var(--brand); font-weight: 700; margin-top: 6px; }
    .reply { white-space: pre-wrap; overflow-wrap: anywhere; background: var(--card); border: 1px solid var(--line);
             border-radius: 8px; padding: 8px 10px; margin: 4px 0 10px; }
    .sys { color: var(--muted); margin: 6px 0; }
    .err { color: var(--danger); }
    .ok { color: var(--ok); }
    .chips { display: flex; flex-wrap: wrap; gap: 8px; }
    .chip { border: 1px solid var(--line); background: var(--card); border-radius: 999px; padding: 8px 14px; min-height: 40px; font-weight: 600; font-size: 15px; }
    .chip:hover:not(:disabled) { border-color: var(--brand); }
    .chip:disabled { opacity: 0.5; cursor: not-allowed; }
    .cform { display: flex; align-items: center; gap: 8px; }
    .field { flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px; border: 1.5px solid var(--line); background: var(--paper);
             border-radius: 12px; padding: 0 12px; min-height: 48px; }
    .field:focus-within { border-color: var(--brand); }
    .field span { color: var(--brand); font-weight: 700; }
    .field input { flex: 1; min-width: 0; border: 0; background: transparent; outline: none; font-size: 16px;
                   font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; padding: 12px 0; }
    .row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
    .tablewrap { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 15px; }
    th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--line); white-space: nowrap; }
    th { color: var(--ink-2); font-weight: 600; }
    td.empty { color: var(--muted); white-space: normal; }
    a { color: var(--brand); font-weight: 600; }

    .center { min-height: 100vh; display: grid; place-items: center; padding: 20px; }
    .login { width: 100%; max-width: 460px; display: grid; gap: 14px; }
    .login .head { display: flex; align-items: center; gap: 12px; }
    .avatar { width: 44px; height: 44px; border-radius: 50%; background: var(--green); color: var(--on-green);
              display: grid; place-items: center; font-weight: 800; font-size: 20px; }
    .out { min-height: 64px; }
    @media (max-width: 600px) { .cform .btn { padding: 10px 16px; } .log { height: 300px; } }
    @media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }
</style>
</head>
<body>
"""

ADMIN_LOGIN_HTML = ADMIN_HEAD.replace("__TITLE__", "OOAK admin") + r"""
<main class="center">
    <div class="card login">
        <div class="head">
            <div class="avatar" aria-hidden="true">O</div>
            <div>
                <h1 style="font-size:22px">OOAK admin</h1>
                <p class="sub">Type a command to continue.</p>
            </div>
        </div>
        <form id="f" class="cform" autocomplete="off">
            <label class="sr" for="cmd">Command</label>
            <div class="field">
                <span aria-hidden="true">&rsaquo;</span>
                <input id="cmd" name="cmd" type="text" placeholder="Type a command" autocomplete="off"
                       autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="go">
            </div>
            <button class="btn" type="submit">Run</button>
        </form>
        <div class="log out" id="out" role="status" aria-live="polite"></div>
    </div>
</main>
<script>
(function () {
    'use strict';
    const $ = (id) => document.getElementById(id);
    const cmd = $('cmd');
    const out = $('out');
    const isLogin = (v) => /^login\s/i.test(v);

    function line(text, cls) {
        const d = document.createElement('div');
        d.className = cls || 'sys';
        d.textContent = text;
        out.appendChild(d);
        out.scrollTop = out.scrollHeight;
    }

    cmd.addEventListener('input', () => {
        const t = isLogin(cmd.value) ? 'password' : 'text';
        if (cmd.type !== t) cmd.type = t;
    });

    $('f').addEventListener('submit', async (e) => {
        e.preventDefault();
        const v = cmd.value.trim();
        if (!v) return;
        cmd.value = '';
        cmd.type = 'text';
        line('\u203a ' + (isLogin(v) ? 'login ********' : v), 'cmd');
        try {
            const res = await fetch('/sim/admin/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ command: v })
            });
            const d = await res.json().catch(() => ({}));
            if (res.ok && d.ok) {
                line('Logged in. Opening the dashboard...', 'ok');
                location.reload();
                return;
            }
            line(d.error || d.message || 'Something went wrong. Try again.', res.ok ? 'sys' : 'err');
        } catch (err) {
            line("Couldn't reach the server. Check your connection and try again.", 'err');
        }
        cmd.focus();
    });
    cmd.focus();
})();
</script>
</body>
</html>
"""

ADMIN_DASH_HTML = ADMIN_HEAD.replace("__TITLE__", "OOAK admin dashboard") + r"""
<header class="bar">
    <div class="wrap bar-in">
        <strong>OOAK admin</strong>
        <span class="who">Logged in</span>
        <div class="sp"></div>
        <button class="btn ghost" id="refreshBtn" type="button">Refresh</button>
        <button class="btn ghost" id="logoutBtn" type="button">Log out</button>
    </div>
</header>

<main class="wrap">
    <section aria-label="Live numbers">
        <div class="stats">
            <div class="stat"><b id="sRequests">&ndash;</b><span>Requests</span></div>
            <div class="stat"><b id="sDeals">&ndash;</b><span>Deals</span></div>
            <div class="stat"><b id="sSellers">&ndash;</b><span>Sellers</span></div>
            <div class="stat"><b id="sRevenue">&ndash;</b><span>Revenue</span></div>
            <div class="stat"><b id="sWaitlist">&ndash;</b><span>On the waitlist</span></div>
        </div>
        <p class="warn" id="warn" hidden></p>
    </section>

    <section class="card" aria-labelledby="conTitle">
        <h2 id="conTitle">Command console</h2>
        <p class="sub">Commands run against the live bot as admin. Local commands: help, clear, refresh, logout.</p>
        <div class="log" id="log" role="log" aria-live="polite" aria-label="Console output"></div>
        <div class="chips" id="chips"></div>
        <form class="cform" id="cform" autocomplete="off">
            <label class="sr" for="cin">Command</label>
            <div class="field">
                <span aria-hidden="true">&rsaquo;</span>
                <input id="cin" type="text" placeholder="Type a command" autocomplete="off"
                       autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="send">
            </div>
            <button class="btn" id="runBtn" type="submit">Run</button>
        </form>
    </section>

    <section class="card" aria-labelledby="apTitle">
        <h2 id="apTitle">Autopilot</h2>
        <p class="sub">Turns autopilot on or off for the live bot.</p>
        <div class="row">
            <button class="btn quiet" id="apOn" type="button" aria-pressed="false">Turn on</button>
            <button class="btn quiet" id="apOff" type="button" aria-pressed="false">Turn off</button>
        </div>
    </section>

    <section class="card" aria-labelledby="wlTitle">
        <div class="row">
            <h2 id="wlTitle">Waitlist</h2>
            <div class="sp"></div>
            <a href="/sim/admin/waitlist.csv" download>Download CSV</a>
        </div>
        <div class="tablewrap">
            <table>
                <thead><tr><th scope="col">WhatsApp number</th><th scope="col">Joined</th></tr></thead>
                <tbody id="wlBody"><tr><td class="empty" colspan="2">Loading...</td></tr></tbody>
            </table>
        </div>
        <p class="sub" id="wlNote" hidden></p>
    </section>
</main>

<script>
(function () {
    'use strict';
    const $ = (id) => document.getElementById(id);
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    const log = $('log');
    const cin = $('cin');
    let busy = false;

    function esc(t) { return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
    function fmt(t) {
        return esc(t)
            .replace(/(^|[\s(])\*([^*\n]+)\*(?=$|[\s).,!?:;])/g, '$1<strong>$2</strong>')
            .replace(/(^|[\s(])_([^_\n]+)_(?=$|[\s).,!?:;])/g, '$1<em>$2</em>');
    }

    async function api(path, body) {
        const res = await fetch(path, {
            method: body === undefined ? 'GET' : 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: body === undefined ? undefined : JSON.stringify(body)
        });
        if (res.status === 403) { location.reload(); throw new Error('auth'); }
        if (!res.ok) throw new Error('http');
        return res.json();
    }

    function addLine(cls, text, html) {
        const d = document.createElement('div');
        d.className = cls;
        if (html) d.innerHTML = html; else d.textContent = text;
        log.appendChild(d);
        log.scrollTop = log.scrollHeight;
    }

    function setBusy(b) {
        busy = b;
        $('runBtn').disabled = b;
        document.querySelectorAll('.chip, #apOn, #apOff').forEach((el) => { el.disabled = b; });
    }

    async function run(text) {
        text = (text === undefined ? cin.value : text).trim();
        if (!text || busy) return;
        cin.value = '';
        addLine('cmd', '\u203a ' + text);
        const word = text.toLowerCase();

        if (word === 'clear') { log.innerHTML = ''; return; }
        if (word === 'refresh') { load(); addLine('sys', 'Refreshed.'); return; }
        if (word === 'logout') { logout(); return; }
        if (word === 'help') {
            addLine('sys', 'Local: help, clear, refresh, logout. Anything else is sent to the bot. Try: menu, list requests, list sellers, stats.');
            return;
        }

        setBusy(true);
        try {
            const data = await api('/sim/msg', { message: text, role: 'admin' });
            const replies = data.replies || [];
            if (!replies.length) addLine('sys', 'The bot did not reply to that command.');
            replies.forEach((r) => addLine('reply', '', fmt(r)));
            if (/^autopilot (on|off)$/.test(word)) {
                const on = word.endsWith('on');
                $('apOn').setAttribute('aria-pressed', String(on));
                $('apOff').setAttribute('aria-pressed', String(!on));
            }
            load();
        } catch (e) {
            if (e.message !== 'auth') addLine('err', "Couldn't reach the bot. Check your connection and try again.");
        }
        setBusy(false);
        cin.focus();
    }

    $('cform').addEventListener('submit', (e) => { e.preventDefault(); run(); });
    [['Menu', 'menu'], ['List requests', 'list requests'], ['List sellers', 'list sellers'], ['Stats', 'stats']].forEach((c) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'chip';
        b.textContent = c[0];
        b.title = 'Runs: ' + c[1];
        b.addEventListener('click', () => run(c[1]));
        $('chips').appendChild(b);
    });
    $('apOn').addEventListener('click', () => run('autopilot on'));
    $('apOff').addEventListener('click', () => run('autopilot off'));

    function when(iso) {
        const d = new Date(iso);
        return isNaN(d) ? '' : d.toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
    }

    async function load() {
        try {
            const d = await api('/sim/admin/data');
            $('sRequests').textContent = d.requests;
            $('sDeals').textContent = d.deals;
            $('sSellers').textContent = d.sellers;
            $('sRevenue').textContent = 'GHS ' + d.revenue;
            $('sWaitlist').textContent = d.waitlist_count;

            const warn = $('warn');
            warn.hidden = !(d.warnings && d.warnings.length);
            warn.textContent = (d.warnings || []).join(' ');

            const body = $('wlBody');
            body.innerHTML = '';
            if (!d.waitlist.length) {
                body.innerHTML = '<tr><td class="empty" colspan="2">No sign-ups yet.</td></tr>';
            }
            d.waitlist.forEach((r) => {
                const tr = document.createElement('tr');
                const a = document.createElement('td');
                const b = document.createElement('td');
                a.textContent = r.number;
                b.textContent = when(r.joined);
                tr.appendChild(a);
                tr.appendChild(b);
                body.appendChild(tr);
            });
            const note = $('wlNote');
            note.hidden = d.waitlist_count <= d.waitlist.length;
            note.textContent = 'Showing the latest ' + d.waitlist.length + ' of ' + d.waitlist_count + '. Download the CSV for everyone.';
        } catch (e) { /* keep the last numbers on screen */ }
    }

    async function logout() {
        try { await fetch('/sim/admin/logout', { method: 'POST' }); } catch (e) {}
        location.reload();
    }

    $('refreshBtn').addEventListener('click', load);
    $('logoutBtn').addEventListener('click', logout);

    addLine('sys', 'Logged in. Type help to see local commands, or send a command to the bot.');
    load();
    setInterval(load, 15000);
    cin.focus();
})();
</script>
</body>
</html>
"""

ADMIN_COOKIE = "sim_admin"
ADMIN_TTL = 8 * 3600
_LOGIN_FAILS = {}
_GLOBAL_FAILS = [0, 0.0]
_LOCK_SECONDS = 15 * 60


def _admin_secret():
    s = getattr(config, "SIM_ADMIN_SECRET", None) or os.environ.get("SIM_ADMIN_SECRET") or ""
    return s if len(s) >= 12 else ""


def _sign(secret, exp):
    return hmac.new(secret.encode(), f"ooak-admin:{exp}".encode(), hashlib.sha256).hexdigest()


def _make_token(secret):
    exp = int(time.time()) + ADMIN_TTL
    return f"{exp}.{_sign(secret, exp)}"


def _token_ok(secret, token):
    try:
        exp_s, sig = (token or "").split(".", 1)
        exp = int(exp_s)
        return exp > time.time() and hmac.compare_digest(sig.encode(), _sign(secret, exp).encode())
    except (ValueError, TypeError):
        return False


def _client_ip():
    xff = request.headers.get("X-Forwarded-For", "")
    return (xff.split(",")[-1].strip() or request.remote_addr or "?")


def _login_locked(ip):
    now = time.time()
    if now - _GLOBAL_FAILS[1] > _LOCK_SECONDS:
        _GLOBAL_FAILS[0], _GLOBAL_FAILS[1] = 0, now
    rec = _LOGIN_FAILS.get(ip)
    if rec and now - rec[1] > _LOCK_SECONDS:
        _LOGIN_FAILS.pop(ip, None)
        rec = None
    return (rec is not None and rec[0] >= 5) or _GLOBAL_FAILS[0] >= 40


def _record_fail(ip):
    now = time.time()
    rec = _LOGIN_FAILS.setdefault(ip, [0, now])
    rec[0] += 1
    _GLOBAL_FAILS[0] += 1


def _normalize_number(raw):
    n = re.sub(r"[\s\-().]", "", raw or "")
    if n.startswith("00"):
        n = "+" + n[2:]
    elif n.startswith("0"):
        n = "+233" + n[1:]
    elif n.startswith("233"):
        n = "+" + n
    if n.startswith("+233"):
        return n if re.fullmatch(r"\+233\d{9}", n) else None
    return n if re.fullmatch(r"\+\d{8,15}", n) else None

def register_simulator(app):

    def _get_phone():
        return request.cookies.get("sim_phone") or config.SIMULATOR_PHONE

    def _is_admin():
        if not mode.admin_available():
            return False
        secret = _admin_secret()
        return bool(secret) and _token_ok(secret, request.cookies.get(ADMIN_COOKIE))

    @app.route("/sim", methods=["GET"])
    def sim_index():
        resp = make_response(render_template_string(CHAT_HTML))
        if not request.cookies.get("sim_phone"):
            new_phone = "+233" + str(uuid.uuid4().int)[:9]
            resp.set_cookie("sim_phone", new_phone, max_age=86400)
        return resp
    @app.route("/sim/msg", methods=["POST"])
    def sim_msg():
        data = request.get_json() or {}
        text = (data.get("message") or "").strip()
        role = data.get("role", "buyer")

        if role == "admin" and not _is_admin():
            return jsonify({"error": "unauthorized"}), 403

        if not text:
            return jsonify({"replies": []})

        import app as ooak_app

        phone = config.ADMIN_WHATSAPP_NUMBER if role == "admin" else _get_phone()

        sim_bridge.begin()
        try:
            if role == "admin":
                ooak_app.handle_admin(phone, text)
            elif role == "seller":
                seller = ooak_app.get_seller_by_phone(phone)
                if seller:
                    ooak_app.handle_seller(phone, text)
                else:
                    ooak_app.handle_customer(phone, text)
            else:
                ooak_app.handle_customer(phone, text)
        except Exception as e:
            sim_bridge.capture(phone, f"⚠️ Bot error: {e}")
        replies = sim_bridge.end()

        visible = [body for (to, body) in replies if to == phone]
        return jsonify({"replies": visible})

    @app.route("/sim/reset", methods=["POST"])
    def sim_reset():
        from supabase_client import supabase
        old_phone = _get_phone()
        try:
            supabase.table("users").delete().eq("whatsapp_number", old_phone).execute()
            supabase.table("sellers").delete().eq("whatsapp_number", old_phone).execute()
        except Exception:
            pass

        resp = make_response(jsonify({"ok": True}))
        new_phone = "+233" + str(uuid.uuid4().int)[:9]
        resp.set_cookie("sim_phone", new_phone, max_age=86400)
        return resp

    @app.route("/sim/stats", methods=["GET"])
    def sim_stats():
        from supabase_client import supabase, get_user_by_phone
        try:
            reqs = supabase.table("requests").select("id", count="exact").execute()
            deals = supabase.table("deals").select("id", count="exact").execute()
            sellers = supabase.table("sellers").select("id", count="exact").execute()

            user = get_user_by_phone(_get_phone())
            return jsonify({
                "requests": reqs.count or 0,
                "deals": deals.count or 0,
                "sellers": sellers.count or 0,
                "revenue": 0,
                "user_phone": _get_phone(),
                "user_region": user.get("region_name") if user else None,
            })
        except Exception:
            return jsonify({"requests": 0, "deals": 0, "sellers": 0, "revenue": 0})

    @app.route("/sim/demos", methods=["GET"])
    def sim_demos():
        return jsonify({"scenarios": demo_scripts.list_scenarios()})

    @app.route("/sim/demo/<scenario_id>", methods=["POST"])
    def sim_demo(scenario_id):
        scenario = demo_scripts.get_scenario(scenario_id)
        if not scenario:
            return jsonify({"error": "scenario not found"}), 404

        import app as ooak_app
        phone = _get_phone()

        messages = []
        for role, text, delay in scenario["script"]:
            try:
                sim_bridge.begin()
                if role == "admin":
                    ooak_app.handle_admin(config.ADMIN_WHATSAPP_NUMBER, text)
                elif role == "seller":
                    seller = ooak_app.get_seller_by_phone(phone)
                    if seller:
                        ooak_app.handle_seller(phone, text)
                    else:
                        ooak_app.handle_customer(phone, text)
                else:
                    ooak_app.handle_customer(phone, text)
                replies = sim_bridge.end()

                messages.append({"role": role, "text": text, "delay": int(delay * 1000)})
                for to, body in replies:
                    if to == phone or to == config.ADMIN_WHATSAPP_NUMBER:
                        messages.append({"role": "bot", "text": body, "delay": 600})
            except Exception as e:
                messages.append({"role": "bot", "text": f"⚠️ Error: {e}", "delay": 400})

        return jsonify({"messages": messages})

    @app.route("/sim/waitlist", methods=["POST"])
    def sim_waitlist():
        data = request.get_json(silent=True) or {}
        if data.get("company"):
            return jsonify({"ok": True})

        number = _normalize_number(str(data.get("number") or ""))
        if not number:
            return jsonify({
                "error": "That number doesn't look right. Try 024 123 4567, or start with your country code, like +44."
            }), 400

        from supabase_client import supabase
        try:
            supabase.table("waitlist").upsert(
                {"whatsapp_number": number, "source": "simulator"},
                on_conflict="whatsapp_number",
            ).execute()
        except Exception as e:
            print(f"[waitlist] save failed: {e}")
            return jsonify({"error": "We couldn't save your number just now. Please try again in a minute."}), 500

        return jsonify({"ok": True})

    def _no_store(resp):
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Robots-Tag"] = "noindex, nofollow"
        return resp

    @app.route("/sim/admin", methods=["GET"])
    def sim_admin_page():
        if not mode.admin_available():
            return _no_store(make_response("<h3>Admin is disabled in Demo Mode.</h3>", 404))
        return _no_store(make_response(ADMIN_DASH_HTML if _is_admin() else ADMIN_LOGIN_HTML))

    @app.route("/sim/admin/login", methods=["POST"])
    def sim_admin_login():
        secret = _admin_secret()
        if not secret:
            return jsonify({
                "error": "Admin login isn't set up yet. Add SIM_ADMIN_SECRET (12+ characters) to your environment."
            }), 503

        ip = _client_ip()
        if _login_locked(ip):
            return jsonify({"error": "Too many attempts. Try again in 15 minutes."}), 429

        cmd = str((request.get_json(silent=True) or {}).get("command") or "").strip()
        word, _, arg = cmd.partition(" ")
        word = word.lower()

        if word == "help":
            return jsonify({"message": "Commands: login <code>"})
        if word != "login":
            return jsonify({"error": "Command not recognized. Type help."}), 400

        if not hmac.compare_digest(arg.strip().encode(), secret.encode()):
            _record_fail(ip)
            return jsonify({"error": "That code is wrong."}), 401

        _LOGIN_FAILS.pop(ip, None)
        resp = make_response(jsonify({"ok": True}))
        resp.set_cookie(
            ADMIN_COOKIE, _make_token(secret), max_age=ADMIN_TTL, httponly=True, samesite="Strict",
            secure=request.is_secure or request.headers.get("X-Forwarded-Proto") == "https",
        )
        return _no_store(resp)

    @app.route("/sim/admin/logout", methods=["POST"])
    def sim_admin_logout():
        resp = make_response(jsonify({"ok": True}))
        resp.delete_cookie(ADMIN_COOKIE)
        return _no_store(resp)

    @app.route("/sim/admin/data", methods=["GET"])
    def sim_admin_data():
        if not _is_admin():
            return jsonify({"error": "unauthorized"}), 403

        from supabase_client import supabase
        out = {"requests": 0, "deals": 0, "sellers": 0, "revenue": 0,
               "waitlist_count": 0, "waitlist": [], "warnings": []}
        try:
            reqs = supabase.table("requests").select("id", count="exact").execute()
            deals = supabase.table("deals").select("id, status, final_price", count="exact").execute()
            sellers = supabase.table("sellers").select("id", count="exact").execute()
            out["requests"] = reqs.count or 0
            out["deals"] = deals.count or 0
            out["sellers"] = sellers.count or 0
            out["revenue"] = sum(
                (d.get("final_price") or 0)
                for d in (deals.data or [])
                if d.get("status") in ("paid", "delivery_window", "closed_successful")
            )
        except Exception as e:
            print(f"[admin] stats failed: {e}")
            out["warnings"].append("Couldn't load the live numbers.")

        try:
            wl = (supabase.table("waitlist")
                  .select("whatsapp_number, created_at", count="exact")
                  .order("created_at", desc=True).limit(200).execute())
            out["waitlist_count"] = wl.count or len(wl.data or [])
            out["waitlist"] = [{"number": r.get("whatsapp_number"), "joined": r.get("created_at")} for r in (wl.data or [])]
        except Exception as e:
            print(f"[admin] waitlist failed: {e}")
            out["warnings"].append("Couldn't load the waitlist. If you haven't yet, create the waitlist table (SQL is at the top of simulator_web.py).")

        return _no_store(make_response(jsonify(out)))

    @app.route("/sim/admin/waitlist.csv", methods=["GET"])
    def sim_admin_waitlist_csv():
        if not _is_admin():
            return jsonify({"error": "unauthorized"}), 403

        from supabase_client import supabase
        try:
            rows = (supabase.table("waitlist").select("whatsapp_number, created_at")
                    .order("created_at", desc=True).limit(5000).execute().data or [])
        except Exception as e:
            print(f"[admin] csv failed: {e}")
            return jsonify({"error": "Couldn't load the waitlist."}), 500

        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["whatsapp_number", "joined"])
        for r in rows:
            w.writerow([r.get("whatsapp_number"), r.get("created_at")])
        resp = Response(buf.getvalue(), mimetype="text/csv")
        resp.headers["Content-Disposition"] = "attachment; filename=ooak-waitlist-" + datetime.utcnow().strftime("%Y-%m-%d") + ".csv"
        return _no_store(resp)
