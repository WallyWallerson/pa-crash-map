// Vitest tests for the trickiest website logic: the address bar and the crash card words.
import { describe, expect, test, vi } from "vitest";
import { crashCard, hourText, whenText, wordsAsCodes, type Codes } from "./card";
import { defaultState, parseState, stateToSearch, whereSql, type SeverityGroup } from "./state";
import { STATES, sqlValue, stateFromSearch } from "./usStates";
import { colorBreaks, legendLabels, sumTable, toCsv } from "./stats";
import { loadOnce } from "./ui";
import { hexBoundary } from "./hexgrid";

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
    expect([...sums]).toEqual([["1", { crashes: 15, deaths: 1, serious_injuries: 3, injuries: 0 }],
      ["2", { crashes: 7, deaths: 2, serious_injuries: 0, injuries: 0 }]]);
  });

  test("a Massachusetts file adds up its own injury column", () => {
    const ma = { columns: ["year", "county", "crashes", "deaths", "injuries"], rows: [[2024, "SUFFOLK", 4, 1, 3], [2025, "SUFFOLK", 2, 0, 5]] };
    expect(sumTable(ma, 2024, 2025, ["county"]).get("SUFFOLK")).toEqual({ crashes: 6, deaths: 1, serious_injuries: 0, injuries: 8 });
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

describe("hexagons", () => {
  // Same hexagon as tests/test_hexgrid.py: the pipeline puts Harrisburg (40.2732, -76.8867) in "-3555,1768".
  const ring = hexBoundary("-3555,1768", 7);

  test("the hexagon drawn for an id is around the crashes the pipeline put in it", () => {
    const lons = ring.map((p) => p[0]), lats = ring.map((p) => p[1]);
    expect(Math.min(...lons) < -76.8867 && -76.8867 < Math.max(...lons)).toBe(true);
    expect(Math.min(...lats) < 40.2732 && 40.2732 < Math.max(...lats)).toBe(true);
  });

  test("straight, not tilted: a corner points up and two sides stand straight up and down", () => {
    expect(ring).toHaveLength(7); // 6 corners + the first again
    expect(ring[0]).toEqual(ring[6]);
    expect(ring[1][0]).toBeCloseTo((ring[0][0] + ring[2][0]) / 2, 9); // top corner is right in the middle
    expect(ring[2][0]).toBeCloseTo(ring[3][0], 9); // left side is vertical
    expect(ring[5][0]).toBeCloseTo(ring[0][0], 9); // right side is vertical
  });
});

describe("Massachusetts (Stage MA-4)", () => {
  const MA_YEARS = [2022, 2023, 2024, 2025, 2026];

  test("the address picks the state; anything else is Pennsylvania", () => {
    expect(stateFromSearch("?state=ma&from=2024").key).toBe("ma");
    expect(stateFromSearch("?state=ny").key).toBe("pa");
    expect(stateFromSearch("").key).toBe("pa");
  });

  test("filters Massachusetts doesn't have are dropped from a link", () => {
    const s = parseState("?state=ma&show=serious_injuries&sev=killed,serious&flags=pedestrian,alcohol_related", MA_YEARS, STATES.ma);
    expect(s).toMatchObject({ show: "crashes", severity: ["killed"], flags: ["pedestrian"] });
    expect(parseState("?show=injuries", MA_YEARS, STATES.ma).show).toBe("injuries");
    expect(parseState("?show=injuries", YEARS).show).toBe("crashes"); // Pennsylvania has no "injuries" measure
  });

  test("links keep the state, and MassDOT's words go into SQL safely quoted", () => {
    const s = { ...defaultState(MA_YEARS), severity: ["killed", "unknown"] as SeverityGroup[], flags: ["hit_run"] };
    expect(stateToSearch(s, MA_YEARS, STATES.ma)).toBe("?state=ma&sev=killed,unknown&flags=hit_run");
    expect(whereSql(s, STATES.ma)).toBe("severity in ('Fatal injury', 'Not Reported', 'Unknown', 'Reported but invalid') and hit_run = 1");
    expect(sqlValue("O'BRIEN")).toBe("'O''BRIEN'");
    expect(sqlValue(2301)).toBe("2301");
  });

  test("a Massachusetts crash card uses MassDOT's words and injured count", () => {
    const places = { rows: [["county", "DUKES", "Dukes"], ["town", "OAK BLUFFS", "Oak Bluffs"]] };
    const codes = wordsAsCodes({ severity: ["Non-fatal injury"], road_condition: ["Wet", "Not reported"] }, places);
    const card = crashCard(codes, { crn: "123", severity: "Non-fatal injury", day_of_week: 1, month: 7, hour: 17,
      county: "DUKES", municipality: "OAK BLUFFS", nonfatal_injury_count: 2, road_condition: "Not reported" }, 2025, [2024, 2025, 2026], "MassDOT");
    expect(card.title).toBe("Someone was hurt (Non-fatal injury)");
    expect(card.lines).toEqual(["A Sunday in July 2025, around 5 PM", "Oak Bluffs, Dukes County", "2 people injured"]);
    expect(card.footer).toEqual(["MassDOT crash number 123", "2025 data is preliminary: MassDOT is still receiving reports."]);
  });
});
