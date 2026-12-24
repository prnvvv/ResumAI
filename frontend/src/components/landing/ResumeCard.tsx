import type { RefObject } from "react"

type ResumeCardProps = {
  lookRef: RefObject<HTMLDivElement | null>
  spinRef: RefObject<HTMLDivElement | null>
  boxRef?: RefObject<HTMLDivElement | null>
}

/**
 * The 3D resume card: .pose > .look > .spin > .body.
 * The front always faces the viewer at load; the back shows the AI score ring.
 */
export default function ResumeCard({ lookRef, spinRef, boxRef }: ResumeCardProps) {
  return (
    <div ref={boxRef} className="rsh-box" aria-hidden="true">
      <div className="rsh-pose">
        <div ref={lookRef} className="rsh-look">
          <div ref={spinRef} className="rsh-spin">
            <div className="rsh-body">
              <div className="rsh-cardface rsh-front">
                <div className="rsh-doc">
                  <div className="rsh-r-head">
                    <div className="rsh-r-avatar">AM</div>
                    <div className="rsh-r-id">
                      <p className="rsh-r-name">Alex Morgan</p>
                      <p className="rsh-r-role">Product Designer</p>
                    </div>
                  </div>
                  <div className="rsh-r-divider" />

                  <div className="rsh-r-sec">
                    <div className="rsh-r-label">Experience</div>
                    <div className="rsh-r-row">
                      <span className="rsh-r-strong">Senior Product Designer</span>
                      <span className="rsh-r-meta">High · Wave</span>
                    </div>
                    <span className="rsh-r-bar" style={{ width: "100%" }} />
                    <span className="rsh-r-bar" style={{ width: "60%" }} />
                    <span className="rsh-r-bar" style={{ width: "75%" }} />
                  </div>

                  <div className="rsh-r-sec">
                    <div className="rsh-r-label">Projects</div>
                    <div className="rsh-r-row">
                      <span className="rsh-r-strong">Design System Re-design</span>
                      <span className="rsh-r-meta">2024</span>
                    </div>
                    <span className="rsh-r-bar" style={{ width: "65%" }} />
                  </div>

                  <div className="rsh-r-sec">
                    <div className="rsh-r-label">Skills</div>
                    <div className="rsh-r-chips">
                      <span>Figma</span>
                      <span>UI/UX</span>
                      <span>Product Strategy</span>
                    </div>
                  </div>

                  <div className="rsh-r-sec">
                    <div className="rsh-r-label">Education</div>
                    <p className="rsh-r-edu">B.Des. Design</p>
                  </div>

                  <div className="rsh-r-notes">
                    <span className="rsh-r-note rsh-r-note--green">✓ Impact metrics added</span>
                    <span className="rsh-r-note rsh-r-note--amber">✓ Suggestions: Quantify achievements</span>
                  </div>

                  <div className="rsh-r-foot">
                    <span>RESUMAI</span>
                    <span>1 / 1</span>
                  </div>
                </div>
              </div>

              <div className="rsh-cardface rsh-back">
                <div className="rsh-doc rsh-doc--back">
                  <div className="rsh-back-title">AI Score</div>
                  <div className="rsh-ring">
                    <div className="rsh-ring-inner">
                      <strong>86</strong>
                      <span>/ 100</span>
                    </div>
                  </div>
                  <div className="rsh-scores">
                    <div className="rsh-score">
                      <div className="rsh-score-row">
                        <span>Impact</span>
                        <b>90</b>
                      </div>
                      <div className="rsh-score-track">
                        <i style={{ width: "90%" }} />
                      </div>
                    </div>
                    <div className="rsh-score">
                      <div className="rsh-score-row">
                        <span>Keywords</span>
                        <b>82</b>
                      </div>
                      <div className="rsh-score-track">
                        <i style={{ width: "82%" }} />
                      </div>
                    </div>
                    <div className="rsh-score">
                      <div className="rsh-score-row">
                        <span>Formatting</span>
                        <b>86</b>
                      </div>
                      <div className="rsh-score-track">
                        <i style={{ width: "86%" }} />
                      </div>
                    </div>
                  </div>
                  <div className="rsh-back-brand">ResumAI</div>
                </div>
              </div>

              <div className="rsh-cardface rsh-edge rsh-edge--right" />
              <div className="rsh-cardface rsh-edge rsh-edge--left" />
              <div className="rsh-cardface rsh-edge rsh-edge--top" />
              <div className="rsh-cardface rsh-edge rsh-edge--bottom" />
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
