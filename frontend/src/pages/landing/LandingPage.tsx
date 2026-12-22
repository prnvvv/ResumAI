import { useEffect, useRef, useState, type MouseEvent, type ReactNode } from "react";
import { AUTH_PATHS, navigate } from "@/pages/auth/router";
import "@/styles/landing/landing.css";

const WORD = ["R", "E", "S", "U", "M", "A", "I"] as const;
const T = 30;
const CELLS = [96, 86, 86, 96, 106, 96, 52] as const;
const GAP = 3;
const PAD = 0;
const VB_W = PAD * 2 + CELLS.reduce((a, b) => a + b, 0) + GAP * (CELLS.length - 1);
const cellX = (i: number) => PAD + CELLS.slice(0, i).reduce((a, b) => a + b, 0) + GAP * i;
const cellMid = (i: number) => cellX(i) + CELLS[i] / 2;
const STRETCH = 1.75;
const NEAR = 0.14;
const FAR = 0.46;
const TAU = 105;
const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
const approach = (cur: number, target: number, dt: number, tau: number) => target + (cur - target) * Math.exp(-Math.max(0, dt) / tau);
const f = (n: number) => (Math.round(n * 10) / 10).toString();
const pullAt = (d: number, W: number) => (W > 0 ? clamp01((FAR * W - Math.abs(d)) / ((FAR - NEAR) * W)) : 0);

function glyph(ch: string, ox: number, w: number, h: number, base: number) {
  h = Math.max(h, base);
  const a = ox + T / 2;
  const b = ox + w - T / 2;
  const top = T / 2;
  const bot = h - T / 2;
  const bb = base - T / 2;
  const r = (b - a) / 2;
  switch (ch) {
    case "R": {
      const m = top + (bb - top) * 0.46;
      const bu = b - 6;
      const ru = Math.min(r * 0.92, (m - top) / 2);
      return "M" + f(a) + " 0V" + f(h) + "M" + f(a) + " " + f(top) + "H" + f(bu - ru) + "A" + f(ru) + " " + f(ru) + " 0 0 1 " + f(bu) + " " + f(top + ru) + "V" + f(m - ru) + "A" + f(ru) + " " + f(ru) + " 0 0 1 " + f(bu - ru) + " " + f(m) + "H" + f(a) + "M" + f(a + (b - a) * 0.45) + " " + f(m) + "L" + f(b) + " " + f(h);
    }
    case "E":
      return "M" + f(b) + " " + f(top) + "H" + f(a) + "V" + f(bot) + "H" + f(b) + "M" + f(a) + " " + f(top + (bb - top) * 0.48) + "H" + f(b - 8);
    case "S": {
      const m = top + (bb - top) * 0.48;
      const ru = (m - top) / 2;
      const rl = (bot - m) / 2;
      return "M" + f(b) + " " + f(top + ru * 0.6) + "A" + f(ru) + " " + f(ru) + " 0 0 0 " + f(a + ru) + " " + f(top) + "H" + f(b - ru * 0.2) + "M" + f(a + ru) + " " + f(top) + "A" + f(ru) + " " + f(ru) + " 0 0 0 " + f(a) + " " + f(top + ru) + "V" + f(m - ru) + "A" + f(ru) + " " + f(ru) + " 0 0 0 " + f(a + ru) + " " + f(m) + "H" + f(b - rl) + "A" + f(rl) + " " + f(rl) + " 0 0 1 " + f(b) + " " + f(m + rl) + "V" + f(bot - rl) + "A" + f(rl) + " " + f(rl) + " 0 0 1 " + f(b - rl) + " " + f(bot) + "H" + f(a);
    }
    case "U":
      return "M" + f(a) + " 0V" + f(bot - r) + "A" + f(r) + " " + f(r) + " 0 0 0 " + f(b) + " " + f(bot - r) + "V0";
    case "M": {
      const v = top + (bb - top) * 0.56;
      return "M" + f(a) + " " + f(h) + "V" + f(top) + "L" + f((a + b) / 2) + " " + f(v) + "L" + f(b) + " " + f(top) + "V" + f(h) + "M" + f(a) + " " + f(top) + "V0M" + f(b) + " " + f(top) + "V0";
    }
    case "A": {
      const mid = top + (bb - top) * 0.62;
      return "M" + f(a) + " " + f(h) + "V" + f(top + r) + "A" + f(r) + " " + f(r) + " 0 0 1 " + f(b) + " " + f(top + r) + "V" + f(h) + "M" + f(a) + " " + f(mid) + "H" + f(b);
    }
    case "I":
      return "M" + f((a + b) / 2) + " 0V" + f(h);
  }
  return "";
}

function usePrefersReducedMotion() {
  const [reduced, setReduced] = useState(() =>
    typeof window !== "undefined" && window.matchMedia
      ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
      : false,
  );
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setReduced(mq.matches);
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, []);
  return reduced;
}


function Reveal({ children, delay = 0, className = "" }: { children: ReactNode; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement | null>(null);
  const reduced = usePrefersReducedMotion();
  const [show, setShow] = useState(reduced);
  useEffect(() => {
    if (reduced) { return; }
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) { setShow(true); io.disconnect(); }
    }, { threshold: 0.18 });
    io.observe(el);
    return () => io.disconnect();
  }, [reduced]);
  return (
    <div ref={ref} className={className} style={{ opacity: show ? 1 : 0, transform: show ? "none" : "translateY(22px)", transition: reduced ? "none" : `opacity 650ms cubic-bezier(.16,1,.3,1) ${delay}ms, transform 650ms cubic-bezier(.16,1,.3,1) ${delay}ms` }}>
      {children}
    </div>
  );
}

function Wordmark() {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const pathRefs = useRef<(SVGPathElement | null)[]>([]);
  const state = useRef({ w: 1, centres: WORD.map(() => 0), hs: WORD.map(() => 240), tg: WORD.map(() => 240), base: 240, px: null as number | null, over: false, raf: 0, last: 0, reduced: false });
  const [base, setBase] = useState(240);
  const reduced = usePrefersReducedMotion();
  useEffect(() => { state.current.reduced = reduced; }, [reduced]);

  useEffect(() => {
    const wrap = wrapRef.current;
    const svg = svgRef.current;
    if (!wrap || !svg) return;
    const st = state.current;
    const measure = () => {
      const r = svg.getBoundingClientRect();
      st.w = r.width || 1;
      const scale = st.w / VB_W;
      st.centres = WORD.map((_, i) => cellMid(i) * scale);
      const nextBase = Math.max(160, Math.min(320, Math.round((window.innerHeight * 0.32) / (scale || 1))));
      if (nextBase !== st.base) {
        st.base = nextBase;
        st.hs = WORD.map(() => nextBase);
        st.tg = WORD.map(() => nextBase);
        setBase(nextBase);
      }
    };
    const frame = (now: number) => {
      st.raf = 0;
      const dt = st.last ? Math.min(64, now - st.last) : 16;
      st.last = now;
      const rect = svg.getBoundingClientRect();
      const px = !st.reduced && st.over && st.px !== null ? st.px - rect.left : null;
      let busy = false;
      for (let i = 0; i < WORD.length; i++) {
        const target = px === null ? st.base : st.base * (1 + (STRETCH - 1) * pullAt((st.centres[i] ?? 0) - px, st.w));
        st.tg[i] = target;
        st.hs[i] = st.reduced ? st.tg[i] : approach(st.hs[i], st.tg[i], dt, TAU);
        if (Math.abs(st.hs[i] - st.tg[i]) > 0.3) busy = true;
        const pth = pathRefs.current[i];
        if (pth) pth.setAttribute("d", glyph(WORD[i], cellX(i), CELLS[i], st.hs[i], st.base));
      }
      if (busy) st.raf = window.requestAnimationFrame(frame);
    };
    const schedule = () => { if (!st.raf) st.raf = window.requestAnimationFrame(frame); };
    measure();
    for (let i = 0; i < WORD.length; i++) {
      const pth = pathRefs.current[i];
      if (pth) pth.setAttribute("d", glyph(WORD[i], cellX(i), CELLS[i], st.base, st.base));
    }
    const ro = new ResizeObserver(() => { measure(); schedule(); });
    ro.observe(wrap);
    window.addEventListener("resize", measure);
    const onMove = (e: PointerEvent) => { st.over = true; st.px = e.clientX; schedule(); };
    const onLeave = () => { st.over = false; st.px = null; schedule(); };
    svg.addEventListener("pointermove", onMove);
    svg.addEventListener("pointerleave", onLeave);
    return () => {
      ro.disconnect(); window.removeEventListener("resize", measure);
      svg.removeEventListener("pointermove", onMove); svg.removeEventListener("pointerleave", onLeave);
      if (st.raf) window.cancelAnimationFrame(st.raf);
    };
  }, []);

  const vbh = Math.ceil(base * STRETCH + 6);
  return (
    <div ref={wrapRef} className="landing-hero__wordmark" aria-hidden="true">
      <svg ref={svgRef} viewBox={`0 0 ${VB_W} ${vbh}`}>
        {WORD.map((ch, i) => (
          <path key={i} ref={(el) => { pathRefs.current[i] = el; }} d={glyph(ch, cellX(i), CELLS[i], base, base)} strokeWidth={T} />
        ))}
      </svg>
    </div>
  );
}

function IconScan() {
  return (<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M4 7V5a1 1 0 0 1 1-1h2"/><path d="M17 4h2a1 1 0 0 1 1 1v2"/><path d="M20 17v2a1 1 0 0 1-1 1h-2"/><path d="M7 20H5a1 1 0 0 1-1-1v-2"/><circle cx="11" cy="11" r="3"/><path d="m13.5 13.5 2.5 2.5"/></svg>);
}
function IconTarget() {
  return (<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="3"/><path d="M12 2v3"/><path d="M22 12h-3"/><path d="M12 22v-3"/><path d="M2 12h3"/></svg>);
}
function IconSpark() {
  return (<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m12 3 1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3Z"/><path d="M19 15l.8 2.2 2.2.8-2.2.8L19 21l-.8-2.2L16 18l2.2-.8.8-2.2Z"/></svg>);
}
function IconDoc() {
  return (<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M14 2H7a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7z"/><path d="M14 2v5h5"/><path d="M9 13h6"/><path d="M9 17h4"/></svg>);
}
function IconMatch() {
  return (<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M16 3h5v5"/><path d="M4 20 21 3"/><path d="M21 16v5h-5"/><path d="M15 15 21 21"/><path d="M4 4l5 5"/></svg>);
}
function IconCheck() {
  return (<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M9 11l2 2 4-5"/><path d="M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0Z"/></svg>);
}


function StickerBriefcase({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 120 100" fill="none" aria-hidden="true">
      <path d="M18 34h84a8 8 0 0 1 8 8v42a8 8 0 0 1-8 8H18a8 8 0 0 1-8-8V42a8 8 0 0 1 8-8Z" fill="#FFE98A" stroke="#0C0C10" strokeWidth="3"/>
      <path d="M42 34V24a6 6 0 0 1 6-6h24a6 6 0 0 1 6 6v10" stroke="#0C0C10" strokeWidth="3"/>
      <path d="M10 56h100" stroke="#0C0C10" strokeWidth="3"/>
      <rect x="52" y="50" width="16" height="12" rx="3" fill="#2731E8" stroke="#0C0C10" strokeWidth="2.5"/>
      <path d="M24 72h18" stroke="#2731E8" strokeWidth="2.5" strokeLinecap="round"/>
    </svg>
  );
}
function StickerMagnifier({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 120 120" fill="none" aria-hidden="true">
      <circle cx="50" cy="48" r="28" fill="#FFF8DE" stroke="#0C0C10" strokeWidth="3"/>
      <circle cx="50" cy="48" r="20" fill="#D7EEFF" stroke="#2731E8" strokeWidth="2.5"/>
      <path d="M71 69l28 28" stroke="#0C0C10" strokeWidth="7" strokeLinecap="round"/>
      <path d="M42 48h16M50 40v16" stroke="#2731E8" strokeWidth="2.5" strokeLinecap="round"/>
      <path d="M38 36c4-6 10-8 16-6" stroke="white" strokeWidth="2.5" strokeLinecap="round"/>
    </svg>
  );
}
function StickerSpark({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 100 100" fill="none" aria-hidden="true">
      <path d="M50 8l7 20 21 2-16 14 5 21-17-11-17 11 5-21-16-14 21-2 7-20Z" fill="#FFE98A" stroke="#0C0C10" strokeWidth="3" strokeLinejoin="round"/>
      <path d="M50 30v16M42 38h16" stroke="#2731E8" strokeWidth="2.8" strokeLinecap="round"/>
      <circle cx="82" cy="24" r="5" fill="#D7F5A5" stroke="#0C0C10" strokeWidth="2"/>
      <circle cx="18" cy="78" r="4" fill="#FFD8CF" stroke="#0C0C10" strokeWidth="2"/>
    </svg>
  );
}
function StickerCard({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 140 110" fill="none" aria-hidden="true">
      <rect x="10" y="18" width="120" height="78" rx="10" fill="#FFF8DE" stroke="#0C0C10" strokeWidth="3"/>
      <path d="M10 38h120" stroke="#0C0C10" strokeWidth="2.5"/>
      <circle cx="32" cy="60" r="10" fill="#D7EEFF" stroke="#2731E8" strokeWidth="2"/>
      <path d="M50 54h40M50 64h28" stroke="#2731E8" strokeWidth="2.5" strokeLinecap="round"/>
      <path d="M96 72l6 6 12-14" stroke="#1A6A2A" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/>
      <path d="M24 26h10" stroke="#2731E8" strokeWidth="2.5" strokeLinecap="round"/>
    </svg>
  );
}
function StickerCheck({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 90 90" fill="none" aria-hidden="true">
      <circle cx="45" cy="45" r="34" fill="#D7F5A5" stroke="#0C0C10" strokeWidth="3"/>
      <path d="M28 46l12 12 22-26" stroke="#1A5A24" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"/>
    </svg>
  );
}
function StickerKeyword({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 150 90" fill="none" aria-hidden="true">
      <rect x="8" y="18" width="88" height="30" rx="15" fill="#FFE98A" stroke="#0C0C10" strokeWidth="2.5" transform="rotate(-6 52 33)"/>
      <text x="24" y="38" fontFamily="ui-monospace,monospace" fontSize="14" fontWeight="700" fill="#0D137A" transform="rotate(-6 52 33)">React</text>
      <rect x="54" y="48" width="86" height="30" rx="15" fill="#D7EEFF" stroke="#0C0C10" strokeWidth="2.5" transform="rotate(7 97 63)"/>
      <text x="70" y="68" fontFamily="ui-monospace,monospace" fontSize="14" fontWeight="700" fill="#0D137A" transform="rotate(7 97 63)">Python</text>
    </svg>
  );
}


const STEPS = [
  {
    num: "01",
    title: "Upload your resume",
    text: "Drop in your existing resume and let ResumAI read your experience, skills, and story.",
    icon: (<svg className="landing-step__icon" viewBox="0 0 72 72" fill="none" aria-hidden="true"><rect x="16" y="10" width="34" height="46" rx="4" fill="#FFF8DE" stroke="#0D137A" strokeWidth="2.5"/><path d="M24 22h18M24 30h14M24 38h16" stroke="#2731E8" strokeWidth="2.2" strokeLinecap="round"/><circle cx="48" cy="48" r="14" fill="#FFE98A" stroke="#0D137A" strokeWidth="2.5"/><path d="M48 42v12M42 48h12" stroke="#2731E8" strokeWidth="2.4" strokeLinecap="round"/></svg>),
  },
  {
    num: "02",
    title: "Add a job description",
    text: "Paste the role you're targeting so we can compare what matters against what?s on the page.",
    icon: (<svg className="landing-step__icon" viewBox="0 0 72 72" fill="none" aria-hidden="true"><rect x="8" y="18" width="30" height="38" rx="4" fill="#FFF8DE" stroke="#0D137A" strokeWidth="2.5"/><path d="M14 28h18M14 35h12" stroke="#2731E8" strokeWidth="2.2" strokeLinecap="round"/><rect x="34" y="14" width="30" height="38" rx="4" fill="#D7EEFF" stroke="#0D137A" strokeWidth="2.5"/><path d="M40 24h18M40 31h12" stroke="#2731E8" strokeWidth="2.2" strokeLinecap="round"/><path d="M28 52l8 4 8-4" stroke="#0D137A" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"/></svg>),
  },
  {
    num: "03",
    title: "Get actionable insights",
    text: "See ATS fit, missing keywords, skill gaps, and clear suggestions you can actually use.",
    icon: (<svg className="landing-step__icon" viewBox="0 0 72 72" fill="none" aria-hidden="true"><circle cx="34" cy="34" r="20" fill="#D7F5A5" stroke="#0D137A" strokeWidth="2.5"/><path d="M26 35l6 6 12-14" stroke="#1A5A24" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/><path d="M54 18l2 5 5 1-4 4 1 5-4-3-4 3 1-5-4-4 5-1 2-5Z" fill="#FFE98A" stroke="#0D137A" strokeWidth="1.8"/></svg>),
  },
];

const FEATURES = [
  { icon: <IconScan />, title: "AI Resume Analysis", text: "Understand how your resume reads?structure, clarity, and the signals that matter." },
  { icon: <IconTarget />, title: "ATS Compatibility Scoring", text: "Get a clear compatibility score and see what helps (or hurts) machine screening." },
  { icon: <IconMatch />, title: "Job Description Matching", text: "Compare your resume against a real role and spot the gaps before you apply." },
  { icon: <IconDoc />, title: "Missing Keyword Detection", text: "Find important keywords and skills the job asks for that your resume doesn?t show yet." },
  { icon: <IconSpark />, title: "Resume Improvement Suggestions", text: "Practical, explainable suggestions?no fluff, no made-up experience." },
  { icon: <IconCheck />, title: "Tailored Resume Versions", text: "Shape targeted versions for different roles while keeping your master resume intact." },
];

function go(path: string) {
  return (e: MouseEvent<HTMLAnchorElement>) => {
    // allow modifier clicks
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    navigate(path);
  };
}

export default function LandingPage() {
  const reduced = usePrefersReducedMotion();
  useEffect(() => { document.title = "ResumAI ? Make your resume work harder"; }, []);

  const scrollToFeatures = (e: MouseEvent<HTMLAnchorElement>) => {
    e.preventDefault();
    const el = document.getElementById("features");
    if (el) el.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
  };

  return (
    <div className="landing">
      <a className="landing-skip" href="#main">Skip to content</a>

      <header className="landing-nav" aria-label="Primary">
        <a className="landing-brand" href="/" onClick={go("/")} aria-label="ResumAI home">
          <span>ResumAI</span>
          <small>?2026</small>
        </a>
        <nav className="landing-nav__actions" aria-label="Account">
          <a className="landing-pill landing-pill--ghost" href={AUTH_PATHS.login} onClick={go(AUTH_PATHS.login)}>Sign in</a>
          <a className="landing-pill landing-pill--solid" href={AUTH_PATHS.signup} onClick={go(AUTH_PATHS.signup)}>Get started</a>
        </nav>
      </header>

      <main id="main">
        <section className="landing-hero" aria-label="ResumAI resume intelligence">
          <p className="landing-hero__kicker">AI-powered resume intelligence</p>
          <Wordmark />

          <div className="landing-hero__stage">
            <div className={"landing-sticker landing-sticker--briefcase" + (reduced ? "" : " float-a")}>
              <StickerBriefcase />
            </div>
            <div className={"landing-sticker landing-sticker--magnifier" + (reduced ? "" : " float-b")}>
              <StickerMagnifier />
            </div>
            <div className={"landing-sticker landing-sticker--spark" + (reduced ? "" : " float-c")}>
              <StickerSpark />
            </div>
            <div className={"landing-sticker landing-sticker--card" + (reduced ? "" : " float-b")}>
              <StickerCard />
            </div>
            <div className={"landing-sticker landing-sticker--check" + (reduced ? "" : " float-a")}>
              <StickerCheck />
            </div>
            <div className={"landing-sticker landing-sticker--keyword" + (reduced ? "" : " float-c")}>
              <StickerKeyword />
            </div>

            <Reveal className="landing-resume-wrap">
              <article className={"landing-resume" + (reduced ? "" : " resume-float")} aria-label="Illustrated resume preview">
                <div className="landing-resume__note">ATS-friendly ?</div>
                <div className="landing-resume__top">
                  <div>
                    <p className="landing-resume__name">ALEX<br />MORGAN</p>
                    <p className="landing-resume__role">Product Designer ? NYC</p>
                  </div>
                  <div className="landing-resume__score" aria-label="Match score 86 out of 100">
                    <strong>86</strong>
                    <span>Match</span>
                  </div>
                </div>
                <div className="landing-resume__section">
                  <p className="landing-resume__label">Experience</p>
                  <div className="landing-resume__line landing-resume__line--w90" />
                  <div className="landing-resume__line landing-resume__line--w75" />
                  <div className="landing-resume__line landing-resume__line--w60" />
                </div>
                <div className="landing-resume__section">
                  <p className="landing-resume__label">Skills</p>
                  <div className="landing-resume__tags">
                    <span className="landing-tag landing-tag--hit">React</span>
                    <span className="landing-tag landing-tag--hit">TypeScript</span>
                    <span className="landing-tag landing-tag--hit">Figma</span>
                    <span className="landing-tag landing-tag--miss">+ SQL</span>
                    <span className="landing-tag">Leadership</span>
                  </div>
                </div>
                <div className="landing-resume__section">
                  <p className="landing-resume__label">Impact</p>
                  <div className="landing-resume__line landing-resume__line--w82" />
                  <div className="landing-resume__line landing-resume__line--w55" />
                </div>
                <div className="landing-resume__stamp">HIRED-READY</div>
              </article>
            </Reveal>
          </div>

          <div className="landing-hero__copy">
            <Reveal>
              <h1 className="landing-heading landing-heading--butter" style={{ fontSize: "clamp(2rem, 5.6vw, 4.6rem)", maxWidth: "980px" }}>
                YOUR RESUME.<br />YOUR NEXT BIG MOVE.
              </h1>
            </Reveal>
            <Reveal delay={80}>
              <p className="landing-hero__lead">
                Scan, score, and tailor your resume against real job descriptions. Understand your strengths, spot missing skills, and improve your chances of getting noticed.
              </p>
            </Reveal>
            <Reveal delay={140}>
              <div className="landing-cta-row">
                <a className="landing-btn landing-btn--primary" href={AUTH_PATHS.signup} onClick={go(AUTH_PATHS.signup)}>
                  Analyse your resume <span aria-hidden="true">?</span>
                </a>
                <a className="landing-btn landing-btn--secondary" href="#features" onClick={scrollToFeatures}>
                  Explore features
                </a>
              </div>
            </Reveal>
          </div>
        </section>


        <section className="landing-section landing-section--cream" id="how-it-works" aria-labelledby="how-heading">
          <div className="landing-section__inner">
            <Reveal className="landing-section__head">
              <p className="landing-eyebrow">How it works</p>
              <h2 id="how-heading" className="landing-heading landing-heading--ink">From upload to opportunity.</h2>
              <p className="landing-lead landing-lead--ink">Three simple steps to understand where your resume stands?and what to do next.</p>
            </Reveal>
            <div className="landing-steps">
              {STEPS.map((step, i) => (
                <Reveal key={step.num} delay={i * 90}>
                  <article className="landing-step">
                    <div className="landing-step__num">{step.num}</div>
                    {step.icon}
                    <h3 className="landing-step__title">{step.title}</h3>
                    <p className="landing-step__text">{step.text}</p>
                  </article>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section className="landing-section landing-section--blue" id="features" aria-labelledby="features-heading">
          <div className="landing-section__inner">
            <Reveal className="landing-section__head landing-section__head--center">
              <p className="landing-eyebrow">Key features</p>
              <h2 id="features-heading" className="landing-heading landing-heading--butter">Built to make every application sharper.</h2>
              <p className="landing-lead landing-lead--butter">Honest insights, clear scores, and suggestions you stay in control of.</p>
            </Reveal>
            <div className="landing-features">
              {FEATURES.map((feat, i) => (
                <Reveal key={feat.title} delay={i * 70}>
                  <article className="landing-feature">
                    <div className="landing-feature__icon">{feat.icon}</div>
                    <h3 className="landing-feature__title">{feat.title}</h3>
                    <p className="landing-feature__text">{feat.text}</p>
                  </article>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section className="landing-final" aria-labelledby="final-heading">
          <div className="landing-final__sticker landing-final__sticker--a" aria-hidden="true"><StickerSpark /></div>
          <div className="landing-final__sticker landing-final__sticker--b" aria-hidden="true"><StickerCheck /></div>
          <div className="landing-final__inner">
            <Reveal className="landing-section__head--center" >
              <p className="landing-eyebrow">Ready when you are</p>
              <h2 id="final-heading" className="landing-heading">YOUR NEXT OPPORTUNITY STARTS HERE.</h2>
              <p className="landing-lead">Give your resume the attention it deserves. Start understanding your resume better with ResumAI.</p>
            </Reveal>
            <Reveal delay={100}>
              <a className="landing-btn landing-btn--dark" href={AUTH_PATHS.signup} onClick={go(AUTH_PATHS.signup)}>
                Get started for free <span aria-hidden="true">?</span>
              </a>
            </Reveal>
          </div>
        </section>
      </main>

      <footer className="landing-footer">
        <div>
          <p className="landing-footer__brand">ResumAI</p>
          <p className="landing-footer__note">? 2026 ResumAI. Resume intelligence, honestly.</p>
        </div>
        <div className="landing-footer__links">
          <a className="landing-inline-link" href={AUTH_PATHS.login} onClick={go(AUTH_PATHS.login)}>Sign in</a>
          <a className="landing-inline-link" href={AUTH_PATHS.signup} onClick={go(AUTH_PATHS.signup)}>Create account</a>
        </div>
      </footer>
    </div>
  );
}
