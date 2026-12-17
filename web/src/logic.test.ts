// Vitest tests for the trickiest website logic: the address bar and the crash card words.
import { describe, expect, test, vi } from "vitest";
import { crashCard, hourText, whenText, type Codes } from "./card";
import { defaultState, parseState, stateToSearch, whereSql } from "./state";
import { colorBreaks, legendLabels, sumTable, toCsv } from "./stats";
import { loadOnce } from "./ui";

const YEARS = Array.from({ length: 20 }, (_, i) => 2006 + i); // 2006-2025

describe("address bar", () => {
  test("no settings = 2021-2025, every crash", () => {
    expect(parseState("", YEARS)).toEqual({ from: 2021, to: 2025, show: "crashes", severity: [], flags: [], hour: null });
  });

  test("reads every setting", () => {
    const s = parseState("?from=2010&to=2012&show=deaths&sev=killed,serious&flags=pedestrian,deer_related&hour=0", YEARS);
    expect(s).toEqual({ from: 2010, to: 2012, show: "deaths", severity: ["killed", "serious"], flags: ["pedestrian", "deer_related"], hour: 0 });
  });

  test("ignores nonsense instead of breaking (or letting odd text into SQL)", () => {
    const s = parseState("?from=1999&to=abc&show=everything&sev=bad&flags=x;drop table&hour=24", YEARS);
    expect(s).toEqual(defaultState(YEARS));
  });

  test("swaps years given backwards", () => {
    expect(parseState("?from=2020&to=2015", YEARS)).toMatchObject({ from: 2015, to: 2020 });
  });

  test("writing then reading gives the same settings; defaults are left out", () => {
    const s = { from: 2015, to: 2020, show: "serious_injuries" as const, severity: ["killed" as const], flags: ["bicycle"], hour: 17 };
    expect(stateToSearch(s, YEARS)).toBe("?from=2015&to=2020&show=serious_injuries&sev=killed&flags=bicycle&hour=17");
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

describe("chart math", () => {
  const table = { columns: ["year", "county", "crashes", "deaths", "serious_injuries"],
    rows: [[2020, 1, 10, 1, 2], [2021, 1, 5, 0, 1], [2021, 2, 7, 2, 0], [2022, 1, 100, 9, 9]] };

  test("adds up only the chosen years, per key", () => {
    const sums = sumTable(table, 2020, 2021, ["county"]);
    expect([...sums]).toEqual([["1", { crashes: 15, deaths: 1, serious_injuries: 3 }], ["2", { crashes: 7, deaths: 2, serious_injuries: 0 }]]);
  });

  test("legend ranges have no gaps or overlaps", () => {
    const breaks = colorBreaks(Array.from({ length: 100 }, (_, i) => i + 1)); // 1..100
    expect(breaks).toEqual([50, 75, 90, 97]);
    expect(legendLabels(breaks)).toEqual(["1–49", "50–74", "75–89", "90–96", "97 or more"]);
  });

  test("tiny numbers: one color step, and a range of one number shows as one number", () => {
    expect(colorBreaks([1, 1, 1, 2, 2])).toEqual([2]);
    expect(legendLabels([2])).toEqual(["1", "2 or more"]);
    expect(colorBreaks([0, 0])).toEqual([]);
    expect(legendLabels([])).toEqual(["1 or more"]);
  });

  test("CSV keeps commas, quotes and spreadsheet formulas safe", () => {
    expect(toCsv(["street", "n"], [['MAIN ST & "A" ST, NORTH', -3], ["=HYPERLINK()", null], ["-2+3+cmd|' /C calc'!A0", -75.16]]))
      .toBe('street,n\r\n"MAIN ST & ""A"" ST, NORTH",-3\r\n\'=HYPERLINK(),\r\n\'-2+3+cmd|\' /C calc\'!A0,-75.16\r\n');
  });
});

describe("downloads", () => {
  test("a file is downloaded once, but a failed download is tried again", async () => {
    const answers = [new Response("", { status: 503 }), Response.json({ ok: 1 })];
    const fetch = vi.fn(async () => answers.shift()!);
    vi.stubGlobal("fetch", fetch);
    await expect(loadOnce("/data/x.json")).rejects.toThrow("503");
    expect(await loadOnce("/data/x.json")).toEqual({ ok: 1 }); // the failure wasn't kept
    expect(await loadOnce("/data/x.json")).toEqual({ ok: 1 }); // and now it's kept
    expect(fetch).toHaveBeenCalledTimes(2);
    vi.unstubAllGlobals();
  });
});
