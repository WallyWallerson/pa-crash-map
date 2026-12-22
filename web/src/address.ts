// "Near an address": finds where a typed address is, with the U.S. Census Bureau's free address finder. It only
// runs when someone presses the button, and the page says that the typed text goes to the Census Bureau (decision 85).
import { STATES, type UsState } from "./usStates";

export type Match = { name: string; at: [number, number]; state: string };
/** The parts we use of the Census Bureau's answer. */
type Answer = { result?: { addressMatches?: {
  matchedAddress: string; coordinates: { x: number; y: number }; addressComponents: { state: string } }[] } };

const FINDER = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress";

const NAMES = Object.values(STATES).flatMap((s) => (s.key === "ct" ? [s.name] : [s.name, s.key])).join("|");
/** The text ends with one of the site's states or a ZIP code. "Ct" is also "Court" ("12 Oak Ct"), so it only counts as
 *  Connecticut after a comma ("1 Main St, Hartford CT"), or on Connecticut's own page. */
const COMPLETE = new RegExp(`(\\b(${NAMES})|,.*\\bct|\\b\\d{5}(-\\d{4})?)\\s*$`, "i");

/** The question's web address. The state shown is added when the text doesn't end with a state or ZIP code. */
export function finderUrl(text: string, us: UsState, callback: string): string {
  const state = us.key.toUpperCase();
  const complete = COMPLETE.test(text) || (us.key === "ct" && /\bct\s*$/i.test(text));
  return `${FINDER}?${new URLSearchParams({ address: complete ? text.trim() : `${text.trim()}, ${state}`,
    benchmark: "Public_AR_Current", format: "jsonp", callback })}`;
}

export const readMatches = (answer: Answer): Match[] => (answer.result?.addressMatches ?? []).map((m) =>
  ({ name: m.matchedAddress, at: [m.coordinates.x, m.coordinates.y], state: m.addressComponents.state }));

let asked = 0;
/** Asks the Census Bureau where an address is. Its server doesn't let web pages read answers the usual way (no CORS),
 *  so this uses the way it documents for web pages: the answer arrives as a small script (JSONP). */
export function findAddress(text: string, us: UsState): Promise<Match[]> {
  return new Promise((resolve, reject) => {
    const callback = `censusAnswer${++asked}`;
    const page = window as unknown as Record<string, unknown>;
    const script = document.createElement("script");
    const end = () => { clearTimeout(timer); script.remove(); page[callback] = () => {}; }; // a late answer does nothing
    const timer = setTimeout(() => { end(); reject(new Error("the Census Bureau's address finder didn't answer")); }, 15_000);
    page[callback] = (answer: Answer) => { end(); resolve(readMatches(answer)); };
    script.onerror = () => { end(); reject(new Error("couldn't reach the Census Bureau's address finder")); };
    script.referrerPolicy = "no-referrer";
    script.src = finderUrl(text, us, callback);
    document.head.append(script);
  });
}
