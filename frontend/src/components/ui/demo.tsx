import BunkumWordmarkHero, { type BunkumWordmarkHeroLink } from "@/components/ui/bunkum-wordmark-hero"

const LANDING_LINKS: BunkumWordmarkHeroLink[] = [
  { label: "Sign in", href: "/auth/login" },
  { label: "Sign up", href: "/auth/signup" },
]

export default function BunkumWordmarkHeroDemo() {
  return <BunkumWordmarkHero links={LANDING_LINKS} />
}
