import { useLandingChrome } from "../components/Layout";
import { ClosingCta } from "../landing/ClosingCta";
import { Faq } from "../landing/Faq";
import { Features } from "../landing/Features";
import { Hero } from "../landing/Hero";
import { HowItWorks } from "../landing/HowItWorks";
import { useReveal } from "../landing/motion";
import { Pricing } from "../landing/Pricing";
import { Proof } from "../landing/Proof";
import { TwelveWeeks } from "../landing/TwelveWeeks";
import { Voices } from "../landing/Voices";

/**
 * The welcome page for visitors who are not logged in (marketing route: home / landing).
 * The story runs promise → proof → what it does → how → demo → voices → offer → questions → ask again.
 */
export function WelcomePage() {
  useLandingChrome();
  const ref = useReveal<HTMLDivElement>();
  return (
    <div ref={ref}>
      <Hero />
      <Proof />
      <Features />
      <HowItWorks />
      <TwelveWeeks />
      <Voices />
      <Pricing />
      <Faq />
      <ClosingCta />
    </div>
  );
}
