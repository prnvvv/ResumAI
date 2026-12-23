import BunkumWordmarkHero, { type BunkumWordmarkHeroLink } from "@/components/ui/bunkum-wordmark-hero"

const LANDING_LINKS: BunkumWordmarkHeroLink[] = [
  { label: "Log in / Sign up", href: "/auth/signup" },
  { label: "Try it out", href: "/upload" },
]

export default function BunkumWordmarkHeroDemo() {
  return <BunkumWordmarkHero links={LANDING_LINKS} />
}
