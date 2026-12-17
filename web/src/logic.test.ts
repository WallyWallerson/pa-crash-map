// Vitest tests for the trickiest website logic: the address bar and the crash card words.
import { describe, expect, test } from "vitest";
import { crashCard, hourText, whenText, type Codes } from "./card";
import { defaultState, parseState, stateToSearch, whereSql } from "./state";

const YEARS = Array.from({ length: 20 }, (_, i) => 2006 + i); // 2006-2025

describe("address bar", () => {
  test("no settings = 2021-2025, every crash", () => {
    expect(parseState("", YEARS)).toEqual({ from: 2021, to: 2025, show: "crashes", severity: [], flags: [] });
  });

  test("reads every setting", () => {
    const s = parseState("?from=2010&to=2012&show=deaths&sev=killed,serious&flags=pedestrian,deer_related", YEARS);
    expect(s).toEqual({ from: 2010, to: 2012, show: "deaths", severity: ["killed", "serious"], flags: ["pedestrian", "deer_related"] });
  });

  test("ignores nonsense instead of breaking (or letting odd text into SQL)", () => {
    const s = parseState("?from=1999&to=abc&show=everything&sev=bad&flags=x;drop table", YEARS);
    expect(s).toEqual(defaultState(YEARS));
  });

  test("swaps years given backwards", () => {
    expect(parseState("?from=2020&to=2015", YEARS)).toMatchObject({ from: 2015, to: 2020 });
  });

  test("writing then reading gives the same settings; defaults are left out", () => {
    const s = { from: 2015, to: 2020, show: "serious_injuries" as const, severity: ["killed" as const], flags: ["bicycle"] };
    expect(stateToSearch(s, YEARS)).toBe("?from=2015&to=2020&show=serious_injuries&sev=killed&flags=bicycle");
    expect(parseState(stateToSearch(s, YEARS), YEARS)).toEqual(s);
    expect(stateToSearch(defaultState(YEARS), YEARS)).toBe("");
  });

  test("filters become SQL", () => {
    expect(whereSql(defaultState(YEARS))).toBe("true");
    expect(whereSql({ ...defaultState(YEARS), severity: ["killed", "injury"], flags: ["pedestrian"] }))
      .toBe("severity in (1, 3, 4, 8) and pedestrian = 1");
  });
});

const CODES: Codes = {
  day_of_week: { "1": "Sunday", "9": "Unknown" },
  severity: { "0": "Property Damage Only", "1": "Fatal" },
  severity_plain: { "0": "No one was hurt", "1": "Someone was killed" },
  county: { "2": "Allegheny" },
  municipality: { "2301": "Pittsburgh City" },
  collision_type: { "4": "Angle", "99": "Unknown" },
  weather: { "3": "Clear" },
  illumination: { "1": "Daylight" },
  road_condition: { "9": "Wet" },
};

describe("crash card", () => {
  test("hours", () => {
    expect([0, 1, 11, 12, 17, 23].map(hourText)).toEqual(
      ["around midnight", "around 1 AM", "around 11 AM", "around noon", "around 5 PM", "around 11 PM"]);
    expect(hourText(null)).toBe("time unknown");
  });

  test("when, including unknown parts", () => {
    expect(whenText(CODES, 1, 3, 2024, 17)).toBe("A Sunday in March 2024, around 5 PM");
    expect(whenText(CODES, 9, null, 2024, null)).toBe("Sometime in 2024, time unknown");
  });

  test("a whole card; blanks from the tiles ('') are skipped", () => {
    const card = crashCard(CODES, {
      crn: "2024000001", severity: 1, day_of_week: 1, month: 3, hour: "", street: "SMITHFIELD ST & 5TH AV",
      county: 2, municipality: 2301, fatal_count: 1, serious_injury_count: 0, vehicle_count: 2,
      collision_type: 99, weather1: 3, illumination: 1, road_condition: 9,
    }, 2025, 2025);
    expect(card).toEqual({
      title: "Someone was killed (Fatal)",
      lines: [
        "A Sunday in March 2025, time unknown",
        "Smithfield St & 5th Av · Pittsburgh City, Allegheny County",
        "1 person killed · 2 vehicles",
        "Clear · Daylight · Wet road",
      ],
      footer: ["PennDOT crash number 2024000001", "2025 data is preliminary: PennDOT is still receiving reports."],
    });
  });
});
