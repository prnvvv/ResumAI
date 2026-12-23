import { useEffect, useId, useRef, useState, type CSSProperties, type KeyboardEvent as ReactKeyboardEvent, type PointerEvent as ReactPointerEvent } from "react"
import imgClip from "@/assets/bunkum/paper_clip.png"
import imgTie from "@/assets/bunkum/neck_tie.png"
import imgPages from "@/assets/bunkum/pink_pages.png"
import imgBrain from "@/assets/bunkum/brain.png"
import imgBulb from "@/assets/bunkum/idea_bulb.png"
import imgPen from "@/assets/bunkum/pen.png"
import imgOffer from "@/assets/bunkum/offer_letter.png"
import imgCoffee from "@/assets/bunkum/coffee_mug.png"
import imgKeywords from "@/assets/bunkum/keywords_tag.png"

// #region story
// Pure: geometry and easing. No React, no DOM.

export const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x)
/** Frame-rate independent approach toward a target (tau in ms): a critically smooth ease with no overshoot. */
export const approach = (cur: number, target: number, dt: number, tau: number) => target + (cur - target) * Math.exp(-Math.max(0, dt) / tau)

// ---- the wordmark: a grid of flat letters whose stems lengthen under the pointer
export const WORD = ["R", "E", "S", "U", "M", "A", "I"] as const
export const T = 34 // stem thickness, viewBox units (bold, slightly refined weight)
export const CELLS = [102, 94, 96, 102, 124, 102, 58] as const
export const GAP = 4
export const PAD = 0
export const VB_W = PAD * 2 + CELLS.reduce((a, b) => a + b, 0) + GAP * (CELLS.length - 1)
export const cellX = (i: number) => PAD + CELLS.slice(0, i).reduce((a, b) => a + b, 0) + GAP * i
export const cellMid = (i: number) => cellX(i) + CELLS[i] / 2
/** A stretched letter is 1.89x its resting height. */
export const STRETCH = 1.89
export const NEAR = 0.139
export const FAR = 0.462
export const TAU_LETTER = 105
export const baseFor = (H: number, scale: number) => (scale > 0 ? Math.max(Math.round((0.43 * H) / scale), 130) : 280)
export const vbH = (base: number) => Math.ceil(base * STRETCH + 10)
export const pullAt = (d: number, W: number) => (W > 0 ? clamp01((FAR * W - Math.abs(d)) / ((FAR - NEAR) * W)) : 0)

export const f = (n: number) => (Math.round(n * 10) / 10).toString()
export function glyph(ch: string, ox: number, w: number, h: number, base: number) {
  h = Math.max(h, base)
  const a = ox + T / 2
  const b = ox + w - T / 2
  const top = T / 2
  const bot = h - T / 2
  const bb = base - T / 2
  const r = (b - a) / 2
  switch (ch) {
    case "R": {
      const m = top + (bb - top) * 0.46
      const bu = b - 5
      const ru = Math.min(r * 0.92, (m - top) / 2)
      return (
        "M" + f(a) + " 0V" + f(h) +
        "M" + f(a) + " " + f(top) + "H" + f(bu - ru) + "A" + f(ru) + " " + f(ru) + " 0 0 1 " + f(bu) + " " + f(top + ru) + "V" + f(m - ru) + "A" + f(ru) + " " + f(ru) + " 0 0 1 " + f(bu - ru) + " " + f(m) + "H" + f(a) +
        "M" + f(a + (b - a) * 0.45) + " " + f(m) + "L" + f(b) + " " + f(h)
      )
    }
    case "E":
      return "M" + f(b) + " " + f(top) + "H" + f(a) + "V" + f(bot) + "H" + f(b) + "M" + f(a) + " " + f(top + (bb - top) * 0.48) + "H" + f(b - 6)
    case "S": {
      const m = top + (bb - top) * 0.5
      const ru = Math.min((m - top) / 2, (b - a) / 2)
      const rl = Math.min((bot - m) / 2, (b - a) / 2)
      return (
        "M" + f(b) + " " + f(top) + "H" + f(a + ru) + "A" + f(ru) + " " + f(ru) + " 0 0 0 " + f(a) + " " + f(top + ru) + "V" + f(m - ru) + "A" + f(ru) + " " + f(ru) + " 0 0 0 " + f(a + ru) + " " + f(m) +
        "H" + f(b - rl) + "A" + f(rl) + " " + f(rl) + " 0 0 1 " + f(b) + " " + f(m + rl) + "V" + f(bot - rl) + "A" + f(rl) + " " + f(rl) + " 0 0 1 " + f(b - rl) + " " + f(bot) + "H" + f(a)
      )
    }
    case "U":
      return "M" + f(a) + " 0V" + f(bot - r) + "A" + f(r) + " " + f(r) + " 0 0 0 " + f(b) + " " + f(bot - r) + "V0"
    case "M": {
      const v = top + (bb - top) * 0.56
      return "M" + f(a) + " " + f(h) + "V" + f(top) + "L" + f((a + b) / 2) + " " + f(v) + "L" + f(b) + " " + f(top) + "V" + f(h) + "M" + f(a) + " " + f(top) + "V0M" + f(b) + " " + f(top) + "V0"
    }
    case "A": {
      const mid = top + (bb - top) * 0.62
      return "M" + f(a) + " " + f(h) + "V" + f(top + r) + "A" + f(r) + " " + f(r) + " 0 0 1 " + f(b) + " " + f(top + r) + "V" + f(h) + "M" + f(a) + " " + f(mid) + "H" + f(b)
    }
    case "I":
      return "M" + f((a + b) / 2) + " 0V" + f(h)
  }
  return ""
}

export function stretchTargets(px: number | null, centres: number[], W: number, base: number, out: number[]) {
  for (let i = 0; i < WORD.length; i++) out[i] = px === null ? base : base * (1 + (STRETCH - 1) * pullAt((centres[i] ?? 0) - px, W))
  return out
}

// ---- the resume: turns to look at the pointer, and idles round on its own
export const LOOK_X = 28
export const LOOK_Y = 180
export const TAU_LOOK = 280
export const SPIN = 24
export const lookAt = (nx: number, ny: number) => ({ rx: -LOOK_X * Math.max(-1, Math.min(1, ny)), ry: LOOK_Y * Math.max(-1, Math.min(1, nx)) })

/** Gerald: a gently damped pendulum, in radians. */
export function pendulum(a: number, w: number, dtMs: number): [number, number] {
  let t = Math.min(64, Math.max(0, dtMs)) / 1000
  while (t > 0) {
    const h = Math.min(t, 1 / 120)
    w += (-11 * Math.sin(a) - 1.4 * w) * h
    a += w * h
    t -= h
  }
  return [a, w]
}
export const LET_GO = 5
export const letsGo = (pokes: number) => pokes > 0 && pokes % LET_GO === 0

// #endregion

export type BunkumWordmarkHeroProps = {
  height?: string
  brand?: string
  copy?: string
  className?: string
  style?: CSSProperties
}

const CSS =
  ".bkm-root{width:100%;--blue:#2731e8;--deep:#0d137a;--butter:#ffe98a;--ink:#0c0c10;--paper:#fffaf0;--paper-ink:#1a1d4a;--paper-muted:#5c6190;--paper-line:#d9d7cf;position:relative;overflow:clip;color:var(--butter);font-family:BkmSans,ui-sans-serif,system-ui,sans-serif;-webkit-font-smoothing:antialiased;isolation:isolate}" +
  ".dark .bkm-root{--ink:#08080b}" +
  ".bkm-root *{box-sizing:border-box}" +
  ".bkm-root svg,.bkm-root img{max-width:none}" +
  ".bkm-mono{font-family:BkmMono,ui-monospace,monospace;font-size:11px;line-height:1.35;letter-spacing:.06em;text-transform:uppercase}" +
  ".bkm-speck{background-color:var(--blue);background-image:radial-gradient(circle at 30% 40%,rgba(255,255,255,.14) 0 1.2px,transparent 1.8px),radial-gradient(circle at 70% 60%,rgba(0,0,0,.22) 0 1.6px,transparent 2.3px),radial-gradient(circle at 50% 50%,rgba(255,255,255,.08) 0 2.4px,transparent 3px);background-size:37px 41px,53px 47px,113px 97px}" +
  ".bkm-hit:focus-visible{outline:2px solid var(--butter);outline-offset:3px}" +
  ".bkm-word{position:absolute;left:18px;right:18px;top:clamp(18px,3.5vh,44px)}" +
  ".bkm-word svg{display:block;width:100%;height:auto;overflow:visible}" +
  ".bkm-word .bkm-glyph{fill:none;stroke:var(--butter);stroke-linecap:butt;stroke-linejoin:miter;stroke-miterlimit:2}" +
  ".bkm-hit{cursor:pointer;outline:none}" +
  ".bkm-cast{position:absolute;inset:0;z-index:3;pointer-events:none}" +
  ".bkm-cast__item{position:absolute;pointer-events:auto;will-change:transform;transform-origin:50% 0%}" +
  ".bkm-cast__pose{transform-origin:50% 0%}" +
  ".bkm-cast__item svg,.bkm-cast__item img{display:block;width:100%;height:auto;overflow:visible;filter:drop-shadow(4px 6px 0 rgba(13,19,122,.34))}" +
  ".bkm-case{left:calc(clamp(0px,.4vw,8px) - 20px);top:clamp(2px,.6vh,10px);width:clamp(92px,8.8vw,140px)}" +
  ".bkm-case .bkm-cast__pose{transform:rotate(-10deg)}" +
  ".bkm-rae{right:clamp(14px,7vw,124px);top:clamp(170px,36vh,340px);width:clamp(92px,8.8vw,140px)}" +
  ".bkm-rae .bkm-cast__pose{transform:rotate(8deg)}" +
  ".bkm-jo{left:calc(50% - clamp(160px,18vw,264px) - clamp(118px,10.5vw,176px));top:52%;width:clamp(104px,10.5vw,176px)}" +
  ".bkm-jo .bkm-cast__pose{transform:rotate(-14deg)}" +
  ".bkm-stk-brain{left:calc(18px + (100% - 36px) * 0.073);top:calc(clamp(18px,3.5vh,44px) - (100% - 36px) * 0.01);width:clamp(68px,7vw,105px);transform:translate(-50%,-30%)}" +
  ".bkm-stk-brain .bkm-cast__pose{transform:rotate(-6deg)}" +
  ".bkm-stk-brain-char:hover,.bkm-stk-brain-char[data-jolt]{animation:bkm-swing .9s cubic-bezier(.3,1.5,.5,1)}" +
  ".bkm-stk-pen{left:calc(18px + (100% - 36px) * 0.359);top:calc(clamp(18px,3.5vh,44px) + (100% - 36px) * 0.01);width:clamp(58px,5.8vw,88px);transform:translate(-50%,-20%)}" +
  ".bkm-stk-pen .bkm-cast__pose{transform:rotate(12deg)}" +
  ".bkm-stk-pen-char:hover,.bkm-stk-pen-char[data-jolt]{animation:bkm-swing .9s cubic-bezier(.3,1.5,.5,1)}" +
  ".bkm-stk-pages{left:calc(18px + (100% - 36px) * 0.672);top:calc(clamp(18px,3.5vh,44px) + (100% - 36px) * 0.06);width:clamp(72px,7.2vw,112px);transform:translate(-50%,-20%)}" +
  ".bkm-stk-pages .bkm-cast__pose{transform:rotate(4deg)}" +
  ".bkm-stk-pages-char:hover,.bkm-stk-pages-char[data-jolt]{animation:bkm-swing .9s cubic-bezier(.3,1.5,.5,1)}" +
  ".bkm-stk-bulb{left:calc(18px + (100% - 36px) * 0.839);top:calc(clamp(18px,3.5vh,44px) - (100% - 36px) * 0.04);width:clamp(52px,5.2vw,80px);transform:translate(-50%,-20%)}" +
  ".bkm-stk-bulb .bkm-cast__pose{transform:rotate(10deg)}" +
  ".bkm-stk-bulb-char:hover,.bkm-stk-bulb-char[data-jolt]{animation:bkm-swing .9s cubic-bezier(.3,1.5,.5,1)}" +
  ".bkm-stk-offer{left:calc(18px + (100% - 36px) * 0.959);top:calc(clamp(18px,3.5vh,44px) + (100% - 36px) * 0.0);width:clamp(62px,6.2vw,96px);transform:translate(-50%,-20%)}" +
  ".bkm-stk-offer .bkm-cast__pose{transform:rotate(-4deg)}" +
  ".bkm-stk-offer-char:hover,.bkm-stk-offer-char[data-jolt]{animation:bkm-swing .9s cubic-bezier(.3,1.5,.5,1)}" +
  ".bkm-stk-coffee{left:calc(50% + clamp(280px,26vw,420px) - clamp(10px,1vw,18px));top:calc(50% + clamp(30px,5vh,70px));width:clamp(68px,6.8vw,105px)}" +
  ".bkm-stk-coffee .bkm-cast__pose{transform:rotate(-8deg)}" +
  ".bkm-stk-coffee-char:hover,.bkm-stk-coffee-char[data-jolt]{animation:bkm-swing .9s cubic-bezier(.3,1.5,.5,1)}" +
  ".bkm-stk-keywords{left:calc(50% - clamp(280px,26vw,420px) - clamp(60px,6vw,90px));top:calc(50% + clamp(0px,1vh,20px));width:clamp(74px,7.4vw,114px)}" +
  ".bkm-stk-keywords .bkm-cast__pose{transform:rotate(6deg)}" +
  ".bkm-stk-keywords-char:hover,.bkm-stk-keywords-char[data-jolt]{animation:bkm-swing .9s cubic-bezier(.3,1.5,.5,1)}" +
  ".bkm-char{transform-box:fill-box;transform-origin:50% 85%}" +
  ".bkm-char .bkm-limb{stroke:var(--ink);stroke-width:3.2;stroke-linecap:round;fill:none}" +
  ".bkm-char .bkm-hand{fill:var(--butter);stroke:var(--ink);stroke-width:2.2}" +
  ".bkm-char .bkm-shoe{fill:var(--deep);stroke:var(--ink);stroke-width:2}" +
  ".bkm-char .bkm-eye{fill:var(--ink)}" +
  ".bkm-char .bkm-shine{fill:#fff}" +
  ".bkm-char .bkm-blush{fill:#ff9d80;opacity:.58}" +
  ".bkm-char .bkm-mouth{fill:none;stroke:var(--ink);stroke-width:2.5;stroke-linecap:round;stroke-linejoin:round}" +
  ".bkm-char .bkm-tick{transform-box:fill-box;transform-origin:50% 50%;animation:bkm-tick-pop 3.6s ease-in-out infinite}" +
  ".bkm-case-char .bkm-arm-l{transform-origin:18px 60px;animation:bkm-greet 3.6s ease-in-out infinite}" +
  ".bkm-case-char .bkm-arm-r{transform-origin:112px 60px;animation:bkm-sway-r 3.2s ease-in-out infinite .3s}" +
  ".bkm-case-char:hover,.bkm-case-char[data-jolt]{animation:bkm-hop .5s cubic-bezier(.3,1.6,.5,1)}" +
  ".bkm-rae-char .bkm-arm-l{transform-origin:12px 82px;animation:bkm-sway-l 3.4s ease-in-out infinite}" +
  ".bkm-rae-char .bkm-arm-r{transform-origin:94px 82px;animation:bkm-pen 3s ease-in-out infinite .2s}" +
  ".bkm-rae-char:hover,.bkm-rae-char[data-jolt]{animation:bkm-tilt .5s ease}" +
  ".bkm-jo-char .bkm-arm-l{transform-origin:18px 70px;animation:bkm-cheer-l 3.4s ease-in-out infinite}" +
  ".bkm-jo-char .bkm-arm-r{transform-origin:112px 70px;animation:bkm-cheer-r 3.4s ease-in-out infinite .2s}" +
  ".bkm-jo-char .bkm-flap{transform-box:fill-box;transform-origin:50% 0%;animation:bkm-flap-idle 4.4s ease-in-out infinite}" +
  ".bkm-jo-char:hover .bkm-flap,.bkm-jo-char[data-jolt] .bkm-flap{animation:bkm-flap-open .45s ease forwards}" +
  "@keyframes bkm-greet{0%,100%{transform:rotate(0deg)}45%{transform:rotate(-14deg)}65%{transform:rotate(-8deg)}}" +
  "@keyframes bkm-sway-r{0%,100%{transform:rotate(0deg)}50%{transform:rotate(9deg)}}" +
  "@keyframes bkm-sway-l{0%,100%{transform:rotate(0deg)}50%{transform:rotate(-9deg)}}" +
  "@keyframes bkm-pen{0%,100%{transform:rotate(0deg)}50%{transform:rotate(12deg)}}" +
  "@keyframes bkm-cheer-l{0%,100%{transform:rotate(0deg)}50%{transform:rotate(-13deg)}}" +
  "@keyframes bkm-cheer-r{0%,100%{transform:rotate(0deg)}50%{transform:rotate(13deg)}}" +
  "@keyframes bkm-tick-pop{0%,100%{transform:scale(1)}12%{transform:scale(1.14)}24%{transform:scale(1)}}" +
  "@keyframes bkm-flap-idle{0%,100%{transform:scaleY(1)}50%{transform:scaleY(.88)}}" +
  "@keyframes bkm-flap-open{0%{transform:scaleY(1)}100%{transform:scaleY(.55)}}" +
  "@keyframes bkm-hop{0%{transform:translateY(0) scale(1,1)}35%{transform:translateY(-9px) scale(.96,1.05)}70%{transform:translateY(0) scale(1.03,.97)}100%{transform:none}}" +
  "@keyframes bkm-tilt{0%,100%{transform:rotate(0deg)}40%{transform:rotate(-6deg) translateY(-4px)}70%{transform:rotate(3deg)}}" +
  "@keyframes bkm-swing{0%{transform:rotate(0deg) translateY(0)}20%{transform:rotate(-8deg) translateY(-4px)}45%{transform:rotate(6deg) translateY(-2px)}70%{transform:rotate(-3deg)}100%{transform:rotate(0deg) translateY(0)}}" +
  ".bkm-sigfix{position:absolute;left:18px;bottom:16px;width:70px;height:auto;color:var(--butter)}" +
  ".bkm-sigfix path{fill:none;stroke:currentColor;stroke-width:3.4;stroke-linecap:round;stroke-linejoin:round}" +
  ".bkm-copy{position:absolute;right:18px;bottom:18px;max-width:300px;margin:0;text-align:right;font-size:14px;line-height:1.3;font-weight:700;color:var(--butter)}" +
  /* A4 resume */
  ".bkm-box{position:absolute;left:50%;top:50%;--w:clamp(160px,18vw,264px);--h:calc(var(--w) * 1.414);--d:11px;width:var(--w);height:var(--h);margin:calc(var(--h) * -.48) 0 0 calc(var(--w) * -.5);perspective:1400px;pointer-events:none;z-index:4}" +
  ".bkm-pose,.bkm-look,.bkm-spin,.bkm-body{position:absolute;inset:0;transform-style:preserve-3d}" +
  ".bkm-pose{transform:rotateX(8deg) rotateY(-10deg)}" +
  ".bkm-look,.bkm-spin{will-change:transform}" +
  ".bkm-face{position:absolute;backface-visibility:hidden}" +
  ".bkm-paper-front,.bkm-paper-back{width:var(--w);height:var(--h);left:0;top:0;border-radius:4px;outline:2px solid var(--ink);outline-offset:-1px;box-shadow:0 28px 54px rgba(0,0,0,.28),0 8px 18px rgba(0,0,0,.14)}" +
  ".bkm-paper-front{transform:translateZ(calc(var(--d) / 2));background:linear-gradient(180deg,#fffefb 0%,#faf7ef 100%);color:var(--paper-ink)}" +
  ".bkm-paper-front:before{content:'';position:absolute;inset:0;background:linear-gradient(115deg,rgba(255,255,255,.5) 0%,transparent 36%);pointer-events:none;z-index:2}" +
  ".bkm-paper-front:after{content:'';position:absolute;inset:7px;border:1px solid rgba(39,49,232,.12);border-radius:2px;pointer-events:none}" +
  ".bkm-paper-back{transform:rotateY(180deg) translateZ(calc(var(--d) / 2));background:linear-gradient(180deg,#f6f1e4 0%,#ece5d3 100%);color:var(--paper-ink)}" +
  ".bkm-paper-edge{background:#e6decb;outline:1px solid rgba(12,12,16,.4)}" +
  ".bkm-edge-right,.bkm-edge-left{width:var(--d);height:calc(var(--h) - 6px);top:3px;left:calc(50% - (var(--d) / 2))}" +
  ".bkm-edge-right{transform:rotateY(90deg) translateZ(calc(var(--w) / 2 - 2px))}" +
  ".bkm-edge-left{transform:rotateY(-90deg) translateZ(calc(var(--w) / 2 - 2px))}" +
  ".bkm-edge-top,.bkm-edge-bottom{width:calc(var(--w) - 6px);height:var(--d);left:3px;top:calc(50% - (var(--d) / 2))}" +
  ".bkm-edge-top{transform:rotateX(90deg) translateZ(calc(var(--h) / 2 - 2px))}" +
  ".bkm-edge-bottom{transform:rotateX(-90deg) translateZ(calc(var(--h) / 2 - 2px))}" +
  ".bkm-resume{position:absolute;inset:0;padding:15px 15px 12px;display:flex;flex-direction:column;gap:9px;font-family:BkmSans,ui-sans-serif,system-ui,sans-serif}" +
  ".bkm-r-head{display:grid;grid-template-columns:38px 1fr;gap:10px;align-items:center;padding:0 34px 9px 0;border-bottom:2px solid var(--blue)}" +
  ".bkm-r-avatar{width:38px;height:38px;border-radius:10px;background:linear-gradient(135deg,var(--blue),#7ea7ff);color:#fff;display:grid;place-items:center;font-size:14px;font-weight:800;letter-spacing:-.04em;box-shadow:2px 2px 0 var(--ink)}" +
  ".bkm-r-name{margin:0;font-size:14px;line-height:1.05;font-weight:800;letter-spacing:-.025em;color:var(--paper-ink)}" +
  ".bkm-r-role{margin:3px 0 0;font-size:7px;line-height:1.2;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:var(--blue)}" +
  ".bkm-r-contact{margin:5px 0 0;font-size:5.6px;line-height:1.5;color:#6a6f8f;font-weight:600}" +
  ".bkm-r-sec{display:flex;flex-direction:column;gap:5px}" +
  ".bkm-r-label{display:flex;align-items:center;gap:5px;font-size:6.4px;font-weight:800;letter-spacing:.13em;text-transform:uppercase;color:var(--blue)}" +
  ".bkm-r-label:after{content:'';flex:1;height:1px;background:rgba(39,49,232,.22)}" +
  ".bkm-r-row{display:flex;justify-content:space-between;gap:8px;align-items:baseline}" +
  ".bkm-r-job{font-size:7px;font-weight:800;color:var(--paper-ink)}" +
  ".bkm-r-date{font-size:5.6px;font-weight:700;color:var(--paper-muted);white-space:nowrap}" +
  ".bkm-r-line{height:3.6px;border-radius:999px;background:#dfdbd0;width:100%}" +
  ".bkm-r-line.s{width:76%}.bkm-r-line.m{width:60%}.bkm-r-line.xs{width:46%}" +
  ".bkm-r-bul{display:grid;grid-template-columns:7px 1fr;gap:5px;align-items:center}" +
  ".bkm-r-dot{width:3.4px;height:3.4px;border-radius:50%;background:var(--blue)}" +
  ".bkm-r-skills{display:flex;flex-wrap:wrap;gap:4px}" +
  ".bkm-r-pill{padding:3px 6px;border-radius:4px;background:#eeecdf;border:1px solid rgba(39,49,232,.18);color:var(--paper-ink);font-size:5.4px;font-weight:800;line-height:1}" +
  ".bkm-r-tick{display:inline-grid;place-items:center;width:13px;height:13px;border-radius:50%;background:#b9e27c;border:1.2px solid var(--ink);color:var(--ink);font-size:8px;font-weight:900;line-height:1;animation:bkm-tick-pop 3.6s ease-in-out infinite}" +
  ".bkm-r-match{position:absolute;top:11px;right:11px;padding:6px 8px;border-radius:9px;background:var(--blue);color:var(--butter);text-align:center;box-shadow:0 8px 16px rgba(39,49,232,.24);border:1.5px solid var(--ink)}" +
  ".bkm-r-match strong{display:block;font-size:14px;line-height:1;font-weight:800}" +
  ".bkm-r-match span{display:block;margin-top:2px;font-size:4.8px;line-height:1;font-weight:800;letter-spacing:.09em;text-transform:uppercase}" +
  ".bkm-r-foot{margin-top:auto;display:flex;justify-content:space-between;align-items:center;padding-top:6px;border-top:1px solid var(--paper-line);font-size:5px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--paper-muted)}" +
  ".bkm-r-backmark{margin-top:auto;font-size:26px;line-height:.9;font-weight:800;letter-spacing:-.04em;color:rgba(39,49,232,.2);text-align:center}" +
  ".bkm-r-backline{height:1px;background:rgba(39,49,232,.16);margin:12px 20px}" +
  ".bkm-r-backsub{text-align:center;font-size:7px;font-weight:800;letter-spacing:.18em;text-transform:uppercase;color:rgba(39,49,232,.34)}" +
  ".bkm-r-barcode{margin:14px auto 0;width:60%;height:16px;background:repeating-linear-gradient(90deg,rgba(39,49,232,.28) 0 2px,transparent 2px 5px,rgba(39,49,232,.28) 5px 6px,transparent 6px 9px)}" +
  /* toast + cursor */
  ".bkm-toast{position:fixed;left:50%;bottom:24px;z-index:80;transform:translate(-50%,calc(100% + 48px));padding:12px 18px;border-radius:999px;background:var(--butter);color:var(--deep);font-weight:800;font-size:14px;transition:transform .5s cubic-bezier(.2,1.5,.4,1);pointer-events:none;white-space:nowrap}" +
  ".bkm-toast[data-on]{transform:translate(-50%,0)}" +
  ".bkm-cursor{display:none;position:fixed;left:0;top:0;z-index:90;pointer-events:none}" +
  ".bkm-clab{position:absolute;left:16px;top:16px;padding:6px 10px;border-radius:999px;background:var(--butter);color:var(--deep);white-space:nowrap;opacity:0;transform:scale(.5);transform-origin:0 0;transition:transform .3s cubic-bezier(.2,1.5,.4,1),opacity .15s}" +
  ".bkm-cursor[data-label] .bkm-clab{opacity:1;transform:none}" +
  "@media (hover:hover) and (pointer:fine){.bkm-cursor{display:block}}" +
  ".bkm-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}" +
  "@media (max-width:1180px){.bkm-case{left:2px;top:4px;width:clamp(78px,9vw,112px)}.bkm-rae{right:2.5%;top:40%;width:clamp(80px,9.5vw,112px)}.bkm-jo{left:calc(50% - clamp(120px,21vw,180px) - 108px);top:54%;width:clamp(92px,11vw,132px)}}" +
  "@media (max-width:760px){.bkm-word{left:10px;right:10px;top:22px}.bkm-copy{display:none}.bkm-case{left:0px;top:2px;width:74px}.bkm-rae{display:none}.bkm-jo{left:2.5%;top:auto;bottom:13%;width:94px}.bkm-stk-pages,.bkm-stk-pen,.bkm-stk-bulb,.bkm-stk-offer,.bkm-stk-coffee,.bkm-stk-keywords{display:none}.bkm-stk-brain{left:calc(10px + (100% - 20px) * 0.073);top:calc(22px - (100% - 20px) * 0.01);width:54px}.bkm-box{--w:clamp(120px,42vw,180px);top:54%}}" +
  "@media (prefers-reduced-motion:reduce){.bkm-root *{animation:none!important;transition-duration:.01ms!important;transition-delay:0s!important}}"

const SIG =
  "M14 62c6-22 10-44 8-50-3 10-4 40 0 52 8-14 24-20 26-8 2 13-18 16-22 6M58 40c-2 10 0 22 8 20 7-2 8-14 8-20 0 8 2 18 8 18M92 58c0-8 0-16 2-18 4 10 10 18 14 16 2-6 0-14 0-18M124 20c-2 16-2 30 0 42M140 36c-8 4-14 10-14 12 8 0 14 6 18 14M156 40c-2 10 0 22 8 20 7-2 8-14 8-20 0 8 2 18 8 18M190 58c0-6 0-14 2-18 3 6 4 12 6 12 2-6 4-12 7-12 3 4 3 12 3 18M20 78c50-6 120-10 190-6"

type El = HTMLElement | SVGElement

export default function BunkumWordmarkHero({
  height = "100svh",
  brand = "RESUMAI",
  copy = "Scan, score and tailor your resume against real job descriptions. Honest insights, no account needed for a quick scan.",
  className,
  style,
}: BunkumWordmarkHeroProps) {
  const rootRef = useRef(null as HTMLDivElement | null)
  const cursorRef = useRef(null as HTMLDivElement | null)
  const labelRef = useRef(null as HTMLSpanElement | null)
  const els = useRef({} as Record<string, El | null>)
  const reg = (k: string) => (el: El | null) => {
    els.current[k] = el
  }
  const clipId = "bkm-clip" + useId().replace(/[^a-zA-Z0-9]/g, "")
  const [base, setBase] = useState(280)
  const [toast, setToast] = useState({ text: "", on: false })
  const toastTimer = useRef(0)
  const s = useRef({
    W: 0, H: 0, base: 280, wordX: 0, wordW: 1,
    centres: WORD.map(() => 0), hs: WORD.map(() => 280), tg: WORD.map(() => 280),
    fine: false, still: false, top: 0, left: 0, last: 0,
    px: -1, py: -1, over: false, touching: false, label: "",
    rx: -8, ry: 0, lookActive: false,
    ga: 0.12, gw: 0, pokes: 0, fall: 0, fy: 0, fvy: 0, fr: 0, hy: 0,
    magnet: null as HTMLElement | null, magnetBox: null as DOMRect | null,
    visible: true, raf: 0, cache: new WeakMap() as WeakMap<object, Record<string, string>>,
  })

  const put = (el: El | null | undefined, prop: string, val: string) => {
    if (!el) return
    const c = s.current.cache
    let m = c.get(el)
    if (!m) c.set(el, (m = {}))
    if (m[prop] === val) return
    m[prop] = val
    if (prop === "d" || prop === "transform@" || prop === "stroke-width") el.setAttribute(prop === "transform@" ? "transform" : prop, val)
    else if (prop.charCodeAt(0) === 45) el.style.setProperty(prop, val)
    else (el.style as unknown as Record<string, string>)[prop] = val
  }
  const flag = (el: El | null | undefined, name: string, on: boolean) => {
    if (!el) return
    if (on !== el.hasAttribute(name)) on ? el.setAttribute(name, "") : el.removeAttribute(name)
  }
  const say = (text: string) => {
    setToast({ text, on: true })
    window.clearTimeout(toastTimer.current)
    toastTimer.current = window.setTimeout(() => setToast((t) => ({ ...t, on: false })), 2800)
  }

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return
    const rm = window.matchMedia("(prefers-reduced-motion: reduce)")
    const fp = window.matchMedia("(hover: hover) and (pointer: fine)")
    const sync = () => { s.current.still = rm.matches; s.current.fine = fp.matches; schedule() }
    sync()
    rm.addEventListener("change", sync)
    fp.addEventListener("change", sync)
    return () => { rm.removeEventListener("change", sync); fp.removeEventListener("change", sync); window.clearTimeout(toastTimer.current) }
  }, [])

  const frame = (now: number) => {
    const st = s.current
    st.raf = 0
    const root = rootRef.current
    if (!root || !st.H) return
    const dt = st.last ? Math.min(64, now - st.last) : 16
    st.last = now
    const rect = root.getBoundingClientRect()
    st.left = rect.left
    st.top = rect.top
    const H = st.H
    const W = st.W
    const e = els.current
    let busy = false

    const heroUp = st.top > -H * 0.98
    const pointing = (st.over && st.fine) || st.touching
    const px = !st.still && heroUp && pointing ? st.px - st.left : null
    stretchTargets(px, st.centres, W, st.base, st.tg)
    for (let i = 0; i < WORD.length; i++) {
      st.hs[i] = st.still ? st.tg[i] : approach(st.hs[i], st.tg[i], dt, TAU_LETTER)
      if (Math.abs(st.hs[i] - st.tg[i]) > 0.3) busy = true
      put(e["l" + i], "d", glyph(WORD[i], cellX(i), CELLS[i], st.hs[i], st.base))
    }

    if (st.fall > 0) {
      st.fall += dt; st.fvy += 0.0014 * dt; st.fy = Math.min(260, st.fy + st.fvy * dt); st.fr += dt * 0.3
      if (st.fall > 2300) { st.fall = 0; st.fy = 0; st.fvy = 0; st.fr = 0; st.hy = -120; st.ga = 0.4; st.gw = 0 }
      busy = true
    } else if (!st.still) {
      st.hy = approach(st.hy, 0, dt, 140)
      const q = pendulum(st.ga, st.gw, dt); st.ga = q[0]; st.gw = q[1]
      if (Math.abs(st.gw) > 0.01 || Math.abs(st.hy) > 0.5) busy = true
    }
    put(e.hanger, "transform", "translateY(" + f(st.hy + st.fy) + "px) rotate(" + f((st.ga * 180) / Math.PI + st.fr) + "deg)")

    if (!st.still) {
      if (pointing && heroUp) {
        const look = lookAt((st.px - st.left - W / 2) / (W / 2), (st.py - st.top - H / 2) / (H / 2))
        st.rx = approach(st.rx, look.rx, dt, TAU_LOOK)
        st.ry = approach(st.ry, look.ry, dt, TAU_LOOK)
        st.lookActive = true
      } else {
        st.rx = approach(st.rx, -8, dt, 420)
        st.lookActive = false
        st.ry = st.ry + (SPIN * dt) / 1000
        if (st.ry > 360000) st.ry -= 360000
      }
      busy = true
    }
    put(e.look, "transform", "rotateX(" + f(st.rx) + "deg) rotateY(" + f(st.ry) + "deg)")
    if (st.fine && st.over) put(cursorRef.current, "transform", "translate3d(" + f(st.px) + "px," + f(st.py) + "px,0)")
    if (busy && st.visible) schedule()
  }

  const schedule = () => {
    const st = s.current
    if (!st.raf && typeof window !== "undefined") st.raf = window.requestAnimationFrame(frame)
  }

  useEffect(() => {
    const root = rootRef.current
    if (!root) return
    const measure = () => {
      const st = s.current
      st.W = root.offsetWidth
      st.H = root.offsetHeight
      const w = els.current.word as HTMLElement | null
      if (w) { st.wordX = w.offsetLeft; st.wordW = w.offsetWidth }
      const scale = st.wordW / VB_W
      st.centres = WORD.map((_, i) => st.wordX + cellMid(i) * scale)
      const b = baseFor(st.H, scale)
      if (b !== st.base) { st.base = b; st.hs = WORD.map(() => b); st.tg = WORD.map(() => b); setBase(b) }
      schedule()
    }
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(root)
    const onScroll = () => schedule()
    window.addEventListener("scroll", onScroll, { passive: true })
    const io = new IntersectionObserver((list) => { s.current.visible = list.some((x) => x.isIntersecting); if (s.current.visible) schedule() })
    io.observe(root)
    return () => { ro.disconnect(); io.disconnect(); window.removeEventListener("scroll", onScroll); const st = s.current; if (st.raf) window.cancelAnimationFrame(st.raf); st.raf = 0 }
  }, [])

  const releaseMagnet = () => {
    const st = s.current
    const m = st.magnet
    if (m) { m.style.transform = ""; m.removeAttribute("data-near") }
    st.magnet = null; st.magnetBox = null
  }
  const onMove = (ev: ReactPointerEvent<HTMLDivElement>) => {
    const st = s.current
    if (ev.pointerType !== "mouse") { if (st.touching) { st.px = ev.clientX; st.py = ev.clientY; schedule() } return }
    st.px = ev.clientX; st.py = ev.clientY; st.over = true
    const t = ev.target as Element
    const hit = t.closest ? (t.closest("[data-cursor]") as HTMLElement | null) : null
    const label = hit ? hit.getAttribute("data-cursor") || "" : ""
    if (label !== st.label) { st.label = label; if (labelRef.current) labelRef.current.textContent = label; flag(cursorRef.current, "data-label", !!label) }
    const mag = st.fine && !st.still && t.closest ? (t.closest("[data-magnet]") as HTMLElement | null) : null
    if (mag !== st.magnet) { releaseMagnet(); if (mag) { st.magnet = mag; st.magnetBox = mag.getBoundingClientRect(); mag.setAttribute("data-near", "") } }
    if (st.magnet && st.magnetBox) { const bx = st.magnetBox; const dx = ev.clientX - (bx.left + bx.width / 2); const dy = ev.clientY - (bx.top + bx.height / 2); st.magnet.style.transform = "translate(" + (dx * 0.22).toFixed(1) + "px," + (dy * 0.32).toFixed(1) + "px)" }
    schedule()
  }
  const onLeave = (ev: ReactPointerEvent<HTMLDivElement>) => { const st = s.current; if (ev.pointerType === "mouse") st.over = false; flag(cursorRef.current, "data-label", false); st.label = ""; releaseMagnet(); schedule() }
  const onDown = (ev: ReactPointerEvent<HTMLDivElement>) => { const st = s.current; if (ev.pointerType !== "mouse") { st.touching = true; st.px = ev.clientX; st.py = ev.clientY; schedule() } }
  const onUp = (ev: ReactPointerEvent<HTMLDivElement>) => { if (ev.pointerType !== "mouse") { s.current.touching = false; schedule() } }

  const poke = () => {
    const st = s.current
    if (st.fall > 0) return
    st.pokes += 1
    if (letsGo(st.pokes) && !st.still) { st.fall = 1; st.fvy = -0.4; say("The offer envelope let go. It's fine, it bounces.") }
    else { st.gw += (st.pokes % 2 ? 1 : -1) * (2.2 + Math.random()); if (st.pokes === 3) say("Careful. He's not very strong.") }
    schedule()
  }
  const pokeKey = (ev: ReactKeyboardEvent) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); poke() } }
  const boing = (ev: { currentTarget: Element }) => { const el = ev.currentTarget; el.removeAttribute("data-boing"); window.requestAnimationFrame(() => window.requestAnimationFrame(() => el.setAttribute("data-boing", ""))); jolt(el as HTMLElement) }
  const jolt = (el: HTMLElement | SVGElement) => { el.setAttribute("data-jolt", ""); window.setTimeout(() => el.removeAttribute("data-jolt"), 700) }

  const vbh = vbH(base)
  const rootStyle = { ...style, height } as CSSProperties

  return (
    <div ref={rootRef} className={"bkm-root bkm-speck" + (className ? " " + className : "")} style={rootStyle}
      onPointerMove={onMove} onPointerLeave={onLeave} onPointerDown={onDown} onPointerUp={onUp} onPointerCancel={onUp}>
      <style>{FONTS + CSS}</style>

      <section aria-label={brand + ", resume intelligence"} >
        <div ref={reg("word")} className="bkm-word">
          <h1 className="bkm-sr">{brand}</h1>
          <svg viewBox={"0 0 " + VB_W + " " + vbh} aria-hidden="true">
            <clipPath id={clipId}><rect x={-20} y={0} width={VB_W + 40} height={vbh + 500} /></clipPath>
            <g clipPath={"url(#" + clipId + ")"}>
              {WORD.map((ch, i) => (<path key={i} className="bkm-glyph" ref={reg("l" + i)} d={glyph(ch, cellX(i), CELLS[i], base, base)} strokeWidth={T} />))}
            </g>
          </svg>
        </div>

        <div className="bkm-cast" aria-hidden="true">
          <div className="bkm-cast__item bkm-case">
            <div className="bkm-cast__pose">
              <div className="bkm-hit bkm-char bkm-case-char" data-cursor="Let's work" onClick={boing} onPointerEnter={(e) => jolt(e.currentTarget as unknown as HTMLElement)}>
                <img src={imgTie} alt="" loading="lazy" draggable={false} />
              </div>
            </div>
          </div>

          <div className="bkm-cast__item bkm-rae">
            <div className="bkm-cast__pose">
              <div className="bkm-hit bkm-char bkm-rae-char" data-cursor="Polish me" onClick={(e) => jolt(e.currentTarget as unknown as HTMLElement)} onPointerEnter={(e) => jolt(e.currentTarget as unknown as HTMLElement)}>
                <img src={imgPages} alt="" loading="lazy" draggable={false} />
              </div>
            </div>
          </div>

          <div className="bkm-cast__item bkm-jo" ref={reg("hanger")}>
            <div className="bkm-cast__pose">
              <div className="bkm-hit bkm-char bkm-jo-char" role="button" tabIndex={0} aria-label="Poke the paper clip" data-cursor="Poke" onClick={poke} onKeyDown={pokeKey} onPointerEnter={(e) => jolt(e.currentTarget as unknown as HTMLElement)}>
                <img src={imgClip} alt="" loading="lazy" draggable={false} />
              </div>
            </div>
          </div>

          <div className="bkm-cast__item bkm-stk-brain">
            <div className="bkm-cast__pose">
              <div className="bkm-hit bkm-char bkm-stk-brain-char" data-cursor="Think" onClick={(e) => jolt(e.currentTarget as unknown as HTMLElement)} onPointerEnter={(e) => jolt(e.currentTarget as unknown as HTMLElement)}>
                <img src={imgBrain} alt="" loading="lazy" draggable={false} />
              </div>
            </div>
          </div>
          <div className="bkm-cast__item bkm-stk-pen">
            <div className="bkm-cast__pose">
              <div className="bkm-hit bkm-char bkm-stk-pen-char" data-cursor="Write" onClick={(e) => jolt(e.currentTarget as unknown as HTMLElement)} onPointerEnter={(e) => jolt(e.currentTarget as unknown as HTMLElement)}>
                <img src={imgPen} alt="" loading="lazy" draggable={false} />
              </div>
            </div>
          </div>
          <div className="bkm-cast__item bkm-stk-pages">
            <div className="bkm-cast__pose">
              <div className="bkm-hit bkm-char bkm-stk-pages-char" data-cursor="Polish" onClick={(e) => jolt(e.currentTarget as unknown as HTMLElement)} onPointerEnter={(e) => jolt(e.currentTarget as unknown as HTMLElement)}>
                <img src={imgPages} alt="" loading="lazy" draggable={false} />
              </div>
            </div>
          </div>
          <div className="bkm-cast__item bkm-stk-bulb">
            <div className="bkm-cast__pose">
              <div className="bkm-hit bkm-char bkm-stk-bulb-char" data-cursor="Idea!" onClick={(e) => jolt(e.currentTarget as unknown as HTMLElement)} onPointerEnter={(e) => jolt(e.currentTarget as unknown as HTMLElement)}>
                <img src={imgBulb} alt="" loading="lazy" draggable={false} />
              </div>
            </div>
          </div>
          <div className="bkm-cast__item bkm-stk-offer">
            <div className="bkm-cast__pose">
              <div className="bkm-hit bkm-char bkm-stk-offer-char" data-cursor="Nice!" onClick={(e) => jolt(e.currentTarget as unknown as HTMLElement)} onPointerEnter={(e) => jolt(e.currentTarget as unknown as HTMLElement)}>
                <img src={imgOffer} alt="" loading="lazy" draggable={false} />
              </div>
            </div>
          </div>
          <div className="bkm-cast__item bkm-stk-coffee">
            <div className="bkm-cast__pose">
              <div className="bkm-hit bkm-char bkm-stk-coffee-char" data-cursor="Sip" onClick={(e) => jolt(e.currentTarget as unknown as HTMLElement)} onPointerEnter={(e) => jolt(e.currentTarget as unknown as HTMLElement)}>
                <img src={imgCoffee} alt="" loading="lazy" draggable={false} />
              </div>
            </div>
          </div>
          <div className="bkm-cast__item bkm-stk-keywords">
            <div className="bkm-cast__pose">
              <div className="bkm-hit bkm-char bkm-stk-keywords-char" data-cursor="Catch" onClick={(e) => jolt(e.currentTarget as unknown as HTMLElement)} onPointerEnter={(e) => jolt(e.currentTarget as unknown as HTMLElement)}>
                <img src={imgKeywords} alt="" loading="lazy" draggable={false} />
              </div>
            </div>
          </div>
        </div>

        <div className="bkm-box" aria-hidden="true">
          <div className="bkm-pose">
            <div ref={reg("look")} className="bkm-look">
              <div className="bkm-spin">
                <div className="bkm-body">
                    <div className="bkm-face bkm-paper-front">
                      <div className="bkm-resume">
                        <div className="bkm-r-match"><strong>86%</strong><span>ATS Match</span></div>
                        <div className="bkm-r-head">
                          <div className="bkm-r-avatar">AM</div>
                          <div>
                            <p className="bkm-r-name">Alex Morgan</p>
                            <p className="bkm-r-role">Product Designer</p>
                            <p className="bkm-r-contact">alex.morgan@email.com<br />New York, NY · portfolio.site</p>
                          </div>
                        </div>
                        <div className="bkm-r-sec">
                          <div className="bkm-r-label">Experience</div>
                          <div className="bkm-r-row"><span className="bkm-r-job">Senior Product Designer</span><span className="bkm-r-date">2023 — Now</span></div>
                          <div className="bkm-r-bul"><span className="bkm-r-dot" /><div className="bkm-r-line" /></div>
                          <div className="bkm-r-bul"><span className="bkm-r-dot" /><div className="bkm-r-line m" /></div>
                          <div className="bkm-r-bul"><span className="bkm-r-dot" /><div className="bkm-r-line s" /></div>
                        </div>
                        <div className="bkm-r-sec">
                          <div className="bkm-r-label">Projects</div>
                          <div className="bkm-r-row"><span className="bkm-r-job">Design System Refresh</span><span className="bkm-r-date">2024</span></div>
                          <div className="bkm-r-line m" />
                        </div>
                        <div className="bkm-r-sec">
                          <div className="bkm-r-label">Skills</div>
                          <div className="bkm-r-skills">
                            <span className="bkm-r-pill">Figma</span><span className="bkm-r-pill">React</span><span className="bkm-r-pill">Research</span><span className="bkm-r-pill">UI Systems</span>
                          </div>
                        </div>
                        <div className="bkm-r-sec">
                          <div className="bkm-r-label">Education</div>
                          <div className="bkm-r-row"><span className="bkm-r-job">B.Des, Design</span><span className="bkm-r-date">2019</span></div>
                          <div className="bkm-r-line xs" />
                        </div>
                        <div className="bkm-r-foot"><span>ResumAI</span><span>1 / 1</span></div>
                      </div>
                    </div>
                    <div className="bkm-face bkm-paper-back">
                      <div className="bkm-resume">
                        <div className="bkm-r-backmark">RESUMAI</div>
                        <div className="bkm-r-backline" />
                        <div className="bkm-r-backsub">Resume Intelligence</div>
                        <div className="bkm-r-barcode" />
                      </div>
                    </div>
                  <div className="bkm-face bkm-paper-edge bkm-edge-right" />
                  <div className="bkm-face bkm-paper-edge bkm-edge-left" />
                  <div className="bkm-face bkm-paper-edge bkm-edge-top" />
                  <div className="bkm-face bkm-paper-edge bkm-edge-bottom" />
                </div>
              </div>
            </div>
          </div>
        </div>

        <svg className="bkm-sigfix" viewBox="0 0 220 90" aria-hidden="true"><path d={SIG} /></svg>
        <p className="bkm-copy">{copy}</p>
      </section>

      <div className="bkm-toast" data-on={toast.on ? "" : undefined} role="status" aria-live="polite">{toast.text}</div>
      <div ref={cursorRef} className="bkm-cursor" aria-hidden="true"><span ref={labelRef} className="bkm-clab bkm-mono" /></div>
    </div>
  )
}

const FONTS =
  "@font-face{font-family:BkmSans;font-weight:700;font-display:swap;src:url(data:font/woff2;base64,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) format(\"woff2\")}" +
  "@font-face{font-family:BkmMono;font-weight:400 700;font-display:swap;src:url(data:font/woff2;base64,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) format(\"woff2\")}"