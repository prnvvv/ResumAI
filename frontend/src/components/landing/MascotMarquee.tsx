import { MARQUEE_MASCOTS } from "./mascots"

function MarqueeGroup({ hidden = false }: { hidden?: boolean }) {
  return (
    <div className="rsh-marquee-group" aria-hidden={hidden ? true : undefined}>
      {MARQUEE_MASCOTS.map((mascot) => (
        <img
          key={mascot.name}
          className="rsh-marquee-img"
          src={mascot.src}
          alt=""
          width={92}
          height={92}
          loading="eager"
          fetchPriority="low"
          decoding="async"
          draggable={false}
          title={mascot.name}
        />
      ))}
    </div>
  )
}

/** The unused local mascots scroll in a seamless 40s loop below the hero; hover pauses it. */
export default function MascotMarquee() {
  return (
    <section className="rsh-marquee" aria-label="More mascots from the ResumAI studio">
      <div className="rsh-marquee-track">
        <MarqueeGroup />
        <MarqueeGroup hidden />
      </div>
    </section>
  )
}
