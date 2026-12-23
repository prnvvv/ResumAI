import { useCallback, useEffect, useRef, useState, type FormEvent, type MouseEvent, type ReactNode } from "react";
import { AUTH_PATHS, navigate } from "@/pages/auth/router";
import "@/styles/landing/landing.css";
import BunkumWordmarkHero from "@/components/ui/bunkum-wordmark-hero";
import { Dropzone } from "@/components/upload/Dropzone";
import { AlertIcon, ShieldIcon, SpinnerIcon, UploadIcon, XIcon } from "@/components/upload/icons";
import { ApiError, uploadResume } from "@/lib/ingestion/api";
import { saveGuestSession } from "@/lib/ingestion/session";
import type { JobContextInput } from "@/lib/ingestion/types";
import { formatBytes, validateResumeFile } from "@/lib/ingestion/validation";
import { useAuthSession } from "@/lib/supabase/useAuthSession";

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
function StickerCheck({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 90 90" fill="none" aria-hidden="true">
      <circle cx="45" cy="45" r="34" fill="#D7F5A5" stroke="#0C0C10" strokeWidth="3"/>
      <path d="M28 46l12 12 22-26" stroke="#1A5A24" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"/>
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

function scrollToId(id: string, reduced: boolean) {
  return (e: MouseEvent<HTMLAnchorElement>) => {
    e.preventDefault();
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
  };
}

const EMPTY_CONTEXT: Pick<JobContextInput, "job_description" | "target_role"> = {
  job_description: "",
  target_role: "",
};

function isPdfName(name: string) {
  return name.toLowerCase().endsWith(".pdf");
}

type UploadPhase = "idle" | "uploading" | "done" | "error";

function ResumeUploadSection() {
  const { session } = useAuthSession();
  const accessToken = session?.access_token ?? null;
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [jobDescription, setJobDescription] = useState(EMPTY_CONTEXT.job_description);
  const [targetRole, setTargetRole] = useState(EMPTY_CONTEXT.target_role);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [progress, setProgress] = useState(0);
  const [phase, setPhase] = useState<UploadPhase>("idle");
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => { abortRef.current?.abort(); }, []);

  const handleFile = useCallback((file: File) => {
    if (phase === "uploading") return;
    const v = validateResumeFile(file);
    if (!v.ok) {
      setSelectedFile(null);
      setValidationError(v.message);
      setUploadError(null);
      return;
    }
    setValidationError(null);
    setUploadError(null);
    setSelectedFile(file);
  }, [phase]);

  const clearFile = () => {
    if (phase === "uploading") return;
    setSelectedFile(null);
    setValidationError(null);
  };



  const onSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!selectedFile || phase === "uploading") return;
    const v = validateResumeFile(selectedFile);
    if (!v.ok) { setValidationError(v.message); return; }

    const controller = new AbortController();
    abortRef.current = controller;
    setPhase("uploading");
    setProgress(0);
    setUploadError(null);
    setValidationError(null);

    try {
      const outcome = await uploadResume({
        file: selectedFile,
        jobContext: {
          job_description: jobDescription,
          target_role: targetRole,
          company_name: "",
          experience_level: "",
          additional_context: "",
        },
        auth: { accessToken },
        onProgress: setProgress,
        signal: controller.signal,
      });
      setProgress(100);
      if (outcome.guestToken) {
        saveGuestSession({ documentId: outcome.document.document_id, guestToken: outcome.guestToken });
        setPhase("done");
        navigate("/upload");
        return;
      }
      setPhase("done");
    } catch (err) {
      if (err instanceof ApiError && err.code === "aborted") {
        setUploadError("Upload cancelled. Nothing was saved.");
      } else {
        setUploadError(err instanceof ApiError ? err.message : "Something went wrong while uploading. Please try again.");
      }
      setPhase("error");
    } finally {
      abortRef.current = null;
    }
  };

  return (
    <section className="landing-section landing-section--upload" id="upload" aria-labelledby="upload-heading">
      <div className="landing-section__inner">
        <div className="landing-upload__head">
          <p className="landing-eyebrow">Try it now</p>
          <h2 id="upload-heading" className="landing-heading landing-heading--ink">Upload your resume for instant insights.</h2>
          <p className="landing-lead landing-lead--ink">Get a clear read on your resume before you apply. No account needed.</p>
        </div>

        <div className="landing-upload">
          <div className="landing-upload__main">
            <p className="landing-upload__label">Your resume <span className="landing-upload__req">(required)</span></p>
            <Dropzone disabled={phase === "uploading"} hasFile={Boolean(selectedFile)} onFile={handleFile} />

            {selectedFile ? (
              <div className="landing-upload__file" aria-label="Selected file">
                <span className="landing-upload__file-badge">{isPdfName(selectedFile.name) ? "PDF" : "DOCX"}</span>
                <div className="landing-upload__file-info">
                  <p className="landing-upload__file-name">{selectedFile.name}</p>
                  <p className="landing-upload__file-meta">{formatBytes(selectedFile.size)} · ready to analyse</p>
                </div>
                <button type="button" className="landing-upload__file-remove" onClick={clearFile} disabled={phase === "uploading"} aria-label={`Remove ${selectedFile.name}`}>
                  <XIcon className="upload-icon" />
                </button>
              </div>
            ) : null}

            {validationError ? (
              <div className="landing-upload__notice landing-upload__notice--error" role="alert">
                <AlertIcon className="upload-icon" />
                <p>{validationError}</p>
              </div>
            ) : null}

            <p className="landing-upload__trust">
              <ShieldIcon className="upload-icon upload-icon--sm" />
              <span>PDF or DOCX, up to 10 MB. Private by default.</span>
            </p>
          </div>

          <form className="landing-upload__side" onSubmit={onSubmit} noValidate>
            <p className="landing-upload__label">Target role <span className="landing-upload__opt">(optional)</span></p>
            <p className="landing-upload__hint">Add context so the analysis can be more relevant.</p>

            <label className="landing-upload__field">
              <span className="landing-upload__field-label">Job description</span>
              <textarea
                className="landing-upload__textarea"
                rows={6}
                placeholder="Paste the job description you're targeting…"
                value={jobDescription}
                onChange={(e) => setJobDescription(e.target.value)}
                disabled={phase === "uploading"}
              />
            </label>

            <label className="landing-upload__field">
              <span className="landing-upload__field-label">Target role</span>
              <input
                className="landing-upload__input"
                type="text"
                placeholder="e.g. Frontend Engineer"
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                disabled={phase === "uploading"}
              />
            </label>

            {phase === "uploading" ? (
              <div className="landing-upload__progress" role="status">
                <div className="landing-upload__progress-row">
                  <span className="landing-upload__progress-label">
                    <SpinnerIcon className="upload-icon upload-spin" />
                    {progress >= 95 ? "Processing your resume…" : `Uploading ${progress}%`}
                  </span>
                  <button type="button" className="landing-upload__cancel" onClick={() => abortRef.current?.abort()}>Cancel</button>
                </div>
                <div className="landing-upload__progress-track" role="progressbar" aria-label="Upload progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}>
                  <div className="landing-upload__progress-bar" style={{ transform: `scaleX(${Math.max(progress, 4) / 100})` }} />
                </div>
              </div>
            ) : null}

            {uploadError ? (
              <div className="landing-upload__notice landing-upload__notice--error" role="alert">
                <AlertIcon className="upload-icon" />
                <p>{uploadError}</p>
              </div>
            ) : null}

            <button type="submit" className="landing-btn landing-btn--primary landing-upload__submit" disabled={!selectedFile || phase === "uploading"} aria-busy={phase === "uploading"}>
              {phase === "uploading" ? <SpinnerIcon className="upload-icon upload-spin" /> : <UploadIcon className="upload-icon" />}
              <span>{phase === "uploading" ? "Analysing your resume…" : "Analyse my resume"}</span>
              {phase !== "uploading" ? <span aria-hidden="true">→</span> : null}
            </button>
            <p className="landing-upload__submit-note">You’ll see your extracted resume details right after upload.</p>
          </form>
        </div>
      </div>
    </section>
  );
}

const ACCOUNT_PERKS = [
  { title: "Save resume versions", text: "Keep every tailored resume and come back to it anytime." },
  { title: "Track application history", text: "See what you’ve analysed and where you’ve applied." },
  { title: "Personalized profile & recommendations", text: "Build a profile that powers smarter, role-aware suggestions." },
  { title: "Job-aware tailoring over time", text: "Refine your resume for different roles without starting over." },
];

export default function LandingPage() {
  const reduced = usePrefersReducedMotion();
  useEffect(() => { document.title = "ResumAI - Make your resume work harder"; }, []);

  return (
    <div className="landing">
      <a className="landing-skip" href="#main">Skip to content</a>

      <header className="landing-nav" aria-label="Primary">
        <nav className="landing-nav__actions" aria-label="Account">
          <a className="landing-pill landing-pill--ghost" href="#upload" onClick={scrollToId("upload", reduced)}>Analyse a resume</a>
          <a className="landing-pill landing-pill--ghost" href={AUTH_PATHS.login} onClick={go(AUTH_PATHS.login)}>Sign in</a>
          <a className="landing-pill landing-pill--solid" href={AUTH_PATHS.signup} onClick={go(AUTH_PATHS.signup)}>Get started</a>
        </nav>
      </header>

      <main id="main">
        <BunkumWordmarkHero copy="Scan, score and tailor your resume against real job descriptions. Honest insights, no account needed for a quick scan." />

        <ResumeUploadSection />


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

        <section className="landing-section landing-section--cream" id="why-account" aria-labelledby="account-heading">
          <div className="landing-section__inner landing-account">
            <div className="landing-account__copy">
              <Reveal>
                <p className="landing-eyebrow">More with an account</p>
                <h2 id="account-heading" className="landing-heading landing-heading--ink">Why create a ResumAI account?</h2>
                <p className="landing-lead landing-lead--ink">A quick scan is free for everyone. An account is for when you want ResumAI to remember your work and grow with you.</p>
              </Reveal>
              <Reveal delay={80}>
                <a className="landing-btn landing-btn--dark landing-account__cta" href={AUTH_PATHS.signup} onClick={go(AUTH_PATHS.signup)}>
                  Create your free account <span aria-hidden="true">→</span>
                </a>
              </Reveal>
            </div>
            <div className="landing-account__grid">
              {ACCOUNT_PERKS.map((perk, i) => (
                <Reveal key={perk.title} delay={i * 80}>
                  <article className="landing-perk">
                    <span className="landing-perk__check" aria-hidden="true">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6 9 17l-5-5"/></svg>
                    </span>
                    <div>
                      <h3 className="landing-perk__title">{perk.title}</h3>
                      <p className="landing-perk__text">{perk.text}</p>
                    </div>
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
              <div className="landing-cta-row landing-cta-row--center">
                <a className="landing-btn landing-btn--dark" href="#upload" onClick={scrollToId("upload", reduced)}>
                  Analyse your resume <span aria-hidden="true">→</span>
                </a>
                <a className="landing-btn landing-btn--secondary-light" href={AUTH_PATHS.signup} onClick={go(AUTH_PATHS.signup)}>
                  Create free account
                </a>
              </div>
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
