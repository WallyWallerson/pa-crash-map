// Vitest tests for the trickiest website logic: the address bar and the crash card words.
import { describe, expect, test, vi } from "vitest";
import { crashCard, hourText, matchingStories, whenText, type Codes, type Story } from "./card";
import { defaultState, parseState, stateToSearch, whereSql } from "./state";
import { colorBreaks, legendLabels, sumTable, toCsv } from "./stats";
import { loadOnce } from "./ui";
import { hexBoundary } from "./hexgrid";
import { circle, inPennsylvania, milesBetween, nearestSpot, withinSql } from "./near";
import { milesDriven, perMiles, perPeople, personYears, rateText, type People } from "./rates";
import { spotCard, spotShapes, type Hotspots, type Spot } from "./hotspots";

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

  test("the Dark filter uses PennDOT's lighting codes, and works from a link", () => {
    const s = parseState("?flags=dark,snow_slush_road", YEARS);
    expect(s.flags).toEqual(["dark", "snow_slush_road"]);
    expect(whereSql(s)).toBe("illumination in (2, 3, 6) and snow_slush_road = 1");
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

describe("hot spot card", () => {
  const spot = (over: Partial<Spot> = {}): Spot => ({
    rank: 2, name: "FIFTH AV & PENN AV", county: 2, municipality: 2301, lon: -80.0, lat: 40.44, crashes: 40, deaths: 1,
    serious_injuries: 0, crashes_all_years: 229, types: [[4, 26], [99, 7]], ...over,
  });
  const data = (spots: Spot[]): Hotspots => ({ from: 2021, to: 2025, all_from: 2006, radius_m: 150, spots });

  test("names the place and shows only the counts, with the years they cover", () => {
    const s = spot();
    const card = spotCard(CODES, data([spot({ rank: 1 }), s]), s, 2025);
    expect(card.title).toBe("Hot spot: Fifth Av & Penn Av");
    expect(card.lines).toEqual([
      "Pittsburgh City, Allegheny County",
      "#2 of the 2 intersections with the most crashes in 2021–2025.",
      "2021–2025: 40 crashes · 1 person killed · 0 people seriously injured.",
      "Most common kinds of crash: Angle 65% · Unknown 18%.", // 26 and 7 of 40
      "All years (2006–2025): 229 crashes.",
    ]);
    expect(card.footer[0]).toBe("Counts crashes PennDOT marked as at an intersection of these two streets, within about 150 m (500 feet) of each other.");
    expect(card.footer[1]).toContain("2025 data is preliminary");
  });

  test("no preliminary note when the newest year is finished", () => {
    expect(spotCard(CODES, data([spot()]), spot(), 2026).footer).toHaveLength(1);
  });

  test("map points carry the rank, so a click finds the hot spot", () => {
    const f = spotShapes(data([spot()])).features[0];
    expect(f.properties).toEqual({ rank: 2, name: "#2 Fifth Av & Penn Av" });
    expect(f.geometry).toEqual({ type: "Point", coordinates: [-80.0, 40.44] });
  });
});

describe("story links", () => {
  const STORIES: Story[] = [{ id: "deer", title: "Deer season" }, { id: "dark", title: "After dark" }, { id: "motorcycles", title: "Motorcycles" }];

  test("a crash dot's story list picks the stories, in the order the Stories tab shows them", () => {
    expect(matchingStories("motorcycles,dark", STORIES).map((s) => s.title)).toEqual(["After dark", "Motorcycles"]);
  });

  test("no stories, or ones the site doesn't know, give no links", () => {
    expect(matchingStories("", STORIES)).toEqual([]);
    expect(matchingStories(undefined, STORIES)).toEqual([]);
    expect(matchingStories(["intersections"], STORIES)).toEqual([]);
  });
});

describe("crash rates", () => {
  const people: People = { first: 2020, byYear: [1000, 1100, 1200] }; // 2020, 2021, 2022

  test("each year counts its own population; years outside the Census numbers use the nearest one", () => {
    expect(personYears(people, 2021, 2022)).toBe(2300);
    expect(personYears(people, 2018, 2019)).toBe(2000); // before 2020: the 2020 count
    expect(personYears(people, 2024, 2024)).toBe(1200); // after the last estimate: the last one
  });

  test("per 10,000 people a year", () => {
    expect(perPeople(46, personYears(people, 2021, 2022))).toBeCloseTo(200); // 46 crashes / 2,300 person-years
  });

  test("miles driven add up each year's daily miles, and need every year", () => {
    const daily = new Map([[2023, 1000], [2024, 2000]]);
    expect(milesDriven(daily, 2023, 2024)).toBe(1000 * 365 + 2000 * 366); // 2024 had 366 days
    expect(milesDriven(daily, 2022, 2024)).toBeNull();
    expect(perMiles(3, 300_000_000)).toBe(1);
  });

  test("rates are rounded to what they need", () => {
    expect([152.4, 41.27, 1.274, 0.0812].map(rateText)).toEqual(["152", "41.3", "1.27", "0.08"]);
    expect(rateText(1 / 0)).toBe("–");
  });
});

describe("near me", () => {
  const cityHall: [number, number] = [-75.1636, 39.9524]; // Philadelphia City Hall
  const capitol: [number, number] = [-76.8838, 40.2646]; // the State Capitol in Harrisburg

  test("distance between two points", () => {
    // flat-map check: 0.312° north and 1.720° × cos(40.1°) = 1.316° east -> 1.353° × 69.1 miles = 93.4 miles
    expect(milesBetween(cityHall, capitol)).toBeGreaterThan(93);
    expect(milesBetween(cityHall, capitol)).toBeLessThan(94);
    expect(milesBetween(cityHall, cityHall)).toBe(0);
  });

  test("the nearest hot spot", () => {
    const spot = (rank: number, [lon, lat]: [number, number]) => ({ rank, lon, lat }) as Spot;
    const found = nearestSpot([spot(1, capitol), spot(2, [-75.17, 39.95])], cityHall);
    expect(found?.spot.rank).toBe(2);
    expect(found?.miles).toBeLessThan(0.5);
    expect(nearestSpot([], cityHall)).toBeNull();
  });

  test("only looks things up inside Pennsylvania", () => {
    expect(inPennsylvania(cityHall)).toBe(true);
    expect(inPennsylvania([-74.006, 40.7128])).toBe(false); // New York City
  });

  test("the SQL keeps only numbers from the location, and uses the 1-mile box", () => {
    const sql = withinSql(cityHall, 1);
    expect(sql).toContain("lat between 39.93791 and 39.96689");
    expect(sql).not.toMatch(/[;'"]/);
  });

  test("the circle drawn on the map is about 1 mile from the middle all the way round", () => {
    for (const p of circle(cityHall, 1)) {
      expect(milesBetween(cityHall, p)).toBeGreaterThan(0.99);
      expect(milesBetween(cityHall, p)).toBeLessThan(1.01);
    }
  });
});
