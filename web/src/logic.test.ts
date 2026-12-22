// Vitest tests for the trickiest website logic: the address bar and the crash card words.
import { describe, expect, test, vi } from "vitest";
import { finderUrl, readMatches } from "./address";
import { countyName, crashCard, hourText, matchingStories, titleCase, whenText, wordsAsCodes, type Codes, type Story } from "./card";
import { defaultState, parseState, stateToSearch, whereSql, type SeverityGroup } from "./state";
import { STATES, csvColumns, inState, listName, sharedYears, sqlValue, stateFromSearch, type UsState } from "./usStates";
import { colorBreaks, findPlace, legendLabels, poorlyMapped, sumTable, toCsv, twoPlaces } from "./stats";
import { changeText, changeWindows } from "./change";
import { loadOnce } from "./ui";
import { PART_BYTES, readParts } from "./tiles";
import { hexBoundary, hexFlatKm2 } from "./hexgrid";
import { dotLayer, hexShapes, outlineBox, townName, unfinishedNote } from "./look";
import { OUTLINES, REGIONS } from "./outlines";
import { circle, milesBetween, nearestSpot, withinSql } from "./near";
import { milesDriven, milesRate, perMiles, perPeople, personYears, placePeople, rateText, roundRate, statePeople, type People } from "./rates";
import { spotCard, spotRule, spotShapes, type Hotspots, type Spot } from "./hotspots";

const YEARS = Array.from({ length: 20 }, (_, i) => 2006 + i); // 2006-2025

describe("address bar", () => {
  test("names every object has, like constructor, aren't filters", () => {
    expect(parseState("?sev=constructor,killed,toString", [2024, 2025]).severity).toEqual(["killed"]);
  });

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
    expect(stateToSearch(s, YEARS)).toBe("?state=pa&from=2015&to=2020&show=serious_injuries&sev=killed&flags=bicycle&hour=17");
    expect(parseState(stateToSearch(s, YEARS), YEARS)).toEqual(s);
    expect(stateToSearch(defaultState(YEARS), YEARS)).toBe("?state=pa"); // no state at all would open all states
    expect(stateToSearch(defaultState(YEARS), YEARS, null)).toBe(""); // the all-states page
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
  test("street names keep a small s after an apostrophe", () => {
    expect(titleCase("BEARSE'S WAY & O'HARA ST")).toBe("Bearse's Way & O'Hara St");
  });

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

describe("search", () => {
  const places = new Map([
    ["town:1", { name: "York City, York County", population: 44_800 }],
    ["town:2", { name: "York Township, York County", population: 29_600 }],
    ["town:3", { name: "Pittsburgh City, Allegheny County", population: 303_000 }],
  ]);
  test("capitals and the rest of the name don't matter; the place with the most people wins", () => {
    expect(findPlace("  pittsburgh ", places)).toBe("town:3");
    expect(findPlace("york", places)).toBe("town:1");
    expect(findPlace("York township, york county", places)).toBe("town:2");
  });
  test("half a word or an unknown name finds nothing", () => {
    for (const text of ["pitt", "Boston", " "]) expect(findPlace(text, places)).toBeUndefined();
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

describe("state picker", () => {
  test("every state on the site is in one region and has an outline", () => {
    for (const key of Object.keys(STATES)) {
      expect(Object.values(REGIONS).filter((states) => states.includes(key))).toHaveLength(1);
      expect(OUTLINES[key].path).toMatch(/^M.*Z$/);
    }
  });

  test("the drawing's box holds the whole outline, also left of and above zero", () => {
    const [x, y, wide, high] = outlineBox(["pa"]), [labelX, labelY] = OUTLINES.pa.label;
    expect(x < labelX && labelX < x + wide && y < labelY && labelY < y + high).toBe(true);
    expect(wide / high).toBeGreaterThan(1.3); // Pennsylvania is wider than it is tall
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

  test("a cut hexagon keeps its numbers, and one outside the state isn't drawn", () => {
    const t = { crashes: 5, deaths: 0, serious_injuries: 0, injuries: 0 }, cut: GeoJSON.Geometry = { type: "Polygon", coordinates: [] };
    const { features } = hexShapes(7, new Map([["0,0", t], ["1,0", t], ["2,0", t]]), { "1,0": cut, "2,0": null });
    expect(features).toHaveLength(2);
    expect(features[1]).toMatchObject({ properties: t, geometry: cut });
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
    expect(s).toMatchObject({ show: "crashes", severity: ["killed", "serious"], flags: ["pedestrian"] });
    expect(parseState("?show=injuries", MA_YEARS, STATES.ma).show).toBe("injuries");
    expect(parseState("?show=injuries", YEARS).show).toBe("crashes"); // Pennsylvania has no "injuries" measure
  });

  test("links keep the state, and MassDOT's words go into SQL safely quoted", () => {
    const s = { ...defaultState(MA_YEARS), severity: ["killed", "unknown"] as SeverityGroup[], flags: ["hit_run"] };
    expect(stateToSearch(s, MA_YEARS, STATES.ma)).toBe("?state=ma&sev=killed,unknown&flags=hit_run");
    expect(whereSql(s, STATES.ma)).toBe("severity in ('Fatal injury', 'Not Reported', 'Unknown', 'Reported but invalid') and hit_run = 1");
    expect(sqlValue("O'BRIEN")).toBe("'O''BRIEN'");
    // Massachusetts' serious injury checks the worst-injury column; picked with another button, either one counts
    const both = { ...defaultState(MA_YEARS), severity: ["killed", "serious"] as SeverityGroup[] };
    expect(whereSql(both, STATES.ma)).toBe("(severity in ('Fatal injury') or max_injury in ('Suspected Serious Injury (A)', 'Non-fatal injury - Incapacitating'))");
    expect(whereSql({ ...both, severity: ["killed", "serious"] }, STATES.pa)).toBe("severity in (1, 2)"); // one column: as before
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

describe("Vermont", () => {
  test("counts crashes, not people, on a hot spot's card", () => {
    const vt: Spot = { rank: 1, name: "PUTNEY RD & US-5", county: "Windham", municipality: "Brattleboro", lon: -72.6, lat: 42.9, crashes: 111, deaths: 0,
      injuries: 1, crashes_all_years: 527, types: [["Rear End", 8]] };
    const h: Hotspots = { from: 2022, to: 2026, all_from: 2010, radius_m: 76, method: "distance", spots: [vt] };
    const codes = wordsAsCodes({ collision_type: ["Rear End"] }, { rows: [["county", "Windham", "Windham"], ["town", "Brattleboro", "Brattleboro"]] });
    const card = spotCard(codes, h, vt, [2026], STATES.vt);
    expect(card.title).toBe("Hot spot: Putney Rd & US-5");
    expect(card.lines[2]).toBe("2022–2026: 111 crashes · 0 fatal crashes · 1 injury crash.");
    expect(card.footer[0]).toContain("within 250 feet of this point");
    expect(card.footer[1]).toContain("VTrans");
  });
  test("has the moose and night filters, and no motorcycles", () => {
    const s = parseState("?state=vt&flags=moose_related,night,motorcycle&sev=serious,killed", [2025, 2026], STATES.vt);
    expect(whereSql(s, STATES.vt)).toBe("severity in ('Fatal') and moose_related = 1 and illumination = 'Night'");
  });
  test("writes routes in capitals", () => expect(titleCase("VT ROUTE 2A & 5TH ST")).toBe("VT Route 2A & 5th St"));
});

describe("hot spot card", () => {
  const spot = (over: Partial<Spot> = {}): Spot => ({
    rank: 2, name: "FIFTH AV & PENN AV", county: 2, municipality: 2301, lon: -80.0, lat: 40.44, crashes: 40, deaths: 1,
    serious_injuries: 0, crashes_all_years: 229, types: [[4, 26], [99, 7]], ...over,
  });
  const data = (spots: Spot[]): Hotspots => ({ from: 2021, to: 2025, all_from: 2006, radius_m: 150, spots });

  test("names the place and shows only the counts, with the years they cover", () => {
    const s = spot();
    const card = spotCard(CODES, data([spot({ rank: 1 }), s]), s, [2025]);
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
    expect(spotCard(CODES, data([spot()]), spot(), [2026]).footer).toHaveLength(1);
  });

  test("a Massachusetts hot spot: MassDOT's words, people injured, its own rule and open years", () => {
    const codes = wordsAsCodes({ collision_type: ["Angle"] }, { rows: [["county", "HAMPSHIRE", "Hampshire"], ["town", "NORTHAMPTON", "Northampton"]] });
    const ma = spot({ name: "BRIDGE ST & DAMON RD", county: "HAMPSHIRE", municipality: "NORTHAMPTON", crashes: 10,
      serious_injuries: undefined, injuries: 4, types: [["Angle", 5]] });
    const card = spotCard(codes, { ...data([ma]), from: 2022, to: 2026, method: "point" }, ma, [2024, 2025, 2026], STATES.ma);
    expect(card.title).toBe("Hot spot: Bridge St & Damon Rd");
    expect(card.lines[0]).toBe("Northampton, Hampshire County");
    expect(card.lines[2]).toBe("2022–2026: 10 crashes · 1 person killed · 4 people injured.");
    expect(card.lines[3]).toBe("Most common kinds of crash: Angle 50%.");
    expect(card.footer[0]).toContain("MassDOT placed on this intersection's point");
    expect(card.footer[1]).toBe("2024–2026 data are preliminary: MassDOT is still receiving reports.");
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
    expect(personYears(people, 2023, 2024, { year: 2024, share: 0.5 })).toBe(1800); // 2024 is only half over
    expect(personYears(people, 2021, 2022, { year: 2024, share: 0.5 })).toBe(2300); // not one of these years
  });

  test("per 10,000 people a year", () => {
    expect(perPeople(46, personYears(people, 2021, 2022))).toBeCloseTo(200); // 46 crashes / 2,300 person-years
  });

  test("miles driven add up each year's daily miles, and need every year", () => {
    const daily = new Map([[2023, 1000], [2024, 2000]]);
    expect(milesDriven(daily, 2023, 2024)).toBe(1000 * 365 + 2000 * 366); // 2024 had 366 days
    expect(milesDriven(daily, 2022, 2024)).toBeNull();
    expect(perMiles(3, 300_000_000)).toBe(1);
    expect(milesRate(3, new Map([[2023, 1_000_000]]), { from: 2023, to: 2023 })).toBeCloseTo(0.822); // 3 / 365 million
    // crashes with no county have no miles: no rate, and rounding it must not stop the chart
    expect(roundRate(milesRate(2, undefined, { from: 2023, to: 2023 }))).toBeNaN();
    expect(milesRate(2, daily, { from: 2022, to: 2024 })).toBeNaN();
  });

  test("population from either state's places.json, by year", () => {
    const head = ["kind", "code", "name", "population", "west", "south", "east", "north"];
    const pa = { columns: [...head, "population_by_year"], population_years: [2020, 2021], rows: [
      ["county", 1, "A", 100, 0, 0, 0, 0, [100, 110]], ["county", 2, "B", 50, 0, 0, 0, 0, [50, 40]],
      ["town", 1001, "T", 9, 0, 0, 0, 0, null]] } as never;
    expect(statePeople(pa)).toEqual({ first: 2020, byYear: [150, 150] });
    expect(placePeople(pa, ["town", 1001, "T", 9, 0, 0, 0, 0, null])).toBeNull(); // no Census number for this town
    const ma = { columns: [...head, "county", "population_by_year"], population_years: [2020, 2021], rows: [
      ["county", "X", "X", 300, 0, 0, 0, 0, null, [300, 310]], ["county", "Y", "Y", 200, 0, 0, 0, 0, null, [200, 220]]] } as never;
    expect(statePeople(ma)).toEqual({ first: 2020, byYear: [500, 530] });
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

  test("only looks things up inside the state the page shows", () => {
    expect(inState(STATES.pa, cityHall)).toBe(true);
    expect(inState(STATES.pa, [-74.006, 40.7128])).toBe(false); // New York City
    expect(inState(STATES.ma, [-71.0589, 42.3601])).toBe(true); // Boston
    expect(inState(STATES.ma, cityHall)).toBe(false);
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

describe("near an address", () => {
  const asked = (text: string, us = STATES.pa) => new URL(finderUrl(text, us, "cb")).searchParams.get("address");
  test("adds the state only when the text doesn't end with one", () => {
    expect(asked("414 Grant St, Pittsburgh")).toBe("414 Grant St, Pittsburgh, PA");
    expect(asked("414 Grant St, Pittsburgh, pa ")).toBe("414 Grant St, Pittsburgh, pa");
    expect(asked("414 Grant St 15219")).toBe("414 Grant St 15219");
    expect(asked("1 State St, Augusta, ME", STATES.me)).toBe("1 State St, Augusta, ME");
    expect(asked("10101 Main St, Alma", STATES.ma)).toBe("10101 Main St, Alma, MA"); // a house number isn't a ZIP, "Alma" isn't MA
  });
  test("knows every state on the site, and that Ct can be Court", () => {
    expect(asked("5 Elm St, Dover DE", STATES.va)).toBe("5 Elm St, Dover DE");
    expect(asked("5 Elm St, Concord, New Hampshire", STATES.va)).toBe("5 Elm St, Concord, New Hampshire");
    expect(asked("12 Oak Ct", STATES.va)).toBe("12 Oak Ct, VA");
    expect(asked("12 Oak Ct, Richmond", STATES.va)).toBe("12 Oak Ct, Richmond, VA");
    expect(asked("1 Main St, Hartford CT", STATES.va)).toBe("1 Main St, Hartford CT");
    expect(asked("1 Main St Hartford CT", STATES.ct)).toBe("1 Main St Hartford CT");
  });
  test("typed text can't change the rest of the question", () => {
    expect(new URL(finderUrl("1 Main St&callback=evil", STATES.pa, "cb")).searchParams.getAll("callback")).toEqual(["cb"]);
  });
  test("reads the answer, and no answer is no matches", () => {
    expect(readMatches({ result: { addressMatches: [{ matchedAddress: "414 GRANT ST, PITTSBURGH, PA, 15219",
      coordinates: { x: -79.99731, y: 40.43839 }, addressComponents: { state: "PA" } }] } }))
      .toEqual([{ name: "414 GRANT ST, PITTSBURGH, PA, 15219", at: [-79.99731, 40.43839], state: "PA" }]);
    expect(readMatches({})).toEqual([]);
  });
});

describe("before and after a road change", () => {
  const complete = Array.from({ length: 19 }, (_, i) => 2006 + i); // 2006-2024
  test("the same number of years on both sides, without the year of the change", () => {
    expect(changeWindows(2015, complete)).toEqual({ before: [2010, 2014], after: [2016, 2020], years: 5 });
    expect(changeWindows(2022, complete)).toEqual({ before: [2020, 2021], after: [2023, 2024], years: 2 });
    expect(changeWindows(2006, complete)).toBeNull();
    expect(changeWindows(2024, complete)).toBeNull();
    expect(changeWindows(2015, [])).toBeNull();
  });
  test("the difference in words", () => {
    expect([changeText(10, 7), changeText(50, 54), changeText(1000, 1001), changeText(0, 3)]).toEqual(["30% fewer", "8% more", "about the same", null]);
  });
});

describe("map tiles in parts (Cloudflare)", () => {
  test("a read inside one part, over a border, and past the end", async () => {
    const file = Uint8Array.from({ length: PART_BYTES * 2 + 10 }, (_, i) => (i * 7 + (i >> 8)) % 251);
    const getPart = async (n: number) => file.subarray(n * PART_BYTES, (n + 1) * PART_BYTES);
    const read = async (offset: number, length: number) => [...new Uint8Array(await readParts(getPart, offset, length))];
    for (const [offset, length] of [[0, 100], [500, 7], [PART_BYTES - 3, 6], [5, PART_BYTES * 2], [PART_BYTES, PART_BYTES]]) {
      expect(await read(offset, length)).toEqual([...file.subarray(offset, offset + length)]);
    }
    expect(await read(PART_BYTES * 2, 500)).toEqual([...file.subarray(PART_BYTES * 2)]);
  });
});

describe("all states on one map (both.html)", () => {
  test("only the years that enough states have", () => {
    const pa = [2006, 2007, 2024, 2025], ma = [2002, 2003, 2006, 2007, 2024, 2025, 2026];
    expect(sharedYears([pa, ma])).toEqual([2006, 2007, 2024, 2025]);
    expect(sharedYears([[2020], [2021]])).toEqual([]);
    expect(sharedYears([pa, ma, [2024]])).toEqual([2024]);
    expect(sharedYears([ma, pa, [2024, 2026]], 2)).toEqual([2006, 2007, 2024, 2025, 2026]);
  });
  test("a link leaves out the years the page opens on, and brings back any others", () => {
    const years = [2021, 2022, 2023, 2024, 2025], start = defaultState([2021, 2022, 2023, 2024]);
    expect(parseState("", years, STATES.pa, start)).toMatchObject({ from: 2021, to: 2024 });
    expect(stateToSearch({ ...start, to: 2025 }, years, null, start)).toBe("?to=2025");
    expect(parseState("?to=2025&show=deaths", years, STATES.pa, start)).toMatchObject({ from: 2021, to: 2025, show: "deaths" });
    expect(start.to).toBe(2024); // reading a link doesn't change what the page opens on
  });
  test("a town and a hexagon with the same crashes per area get the same number", () => {
    // on the flat map a hexagon of size 5 covers 3√3/2 × 13² km²
    expect(hexFlatKm2(5)).toBeCloseTo(439.07, 1);
    expect(hexFlatKm2(5) * Math.cos((40.5 * Math.PI) / 180) ** 2).toBeCloseTo(254, 0); // "about 250 km²" on the ground
  });
  test("a New York dot names its own source", () => {
    const codes = wordsAsCodes({ municipality: ["Queens"] });
    const card = crashCard(codes, { crn: "ab1", severity: "injured", municipality: "Queens", nonfatal_injury_count: 1, source: "NYPD" }, 2023, [], "NYS DMV");
    expect([card.title, card.lines[1], card.footer]).toEqual(["Someone was hurt", "Queens", ["NYPD crash number ab1"]]);
  });
  test("the Dark filter uses each state's own lighting words, and a state without it ignores it", () => {
    const dark = (us: UsState) => whereSql(parseState("?flags=dark", YEARS, us), us);
    expect(dark(STATES.pa)).toBe("illumination in (2, 3, 6)");
    expect(dark(STATES.ct)).toContain("'Dark-Not Lighted'");
    expect(dark(STATES.ma)).toBe("true");
  });

  test("Connecticut has its own page, but New York doesn't", () => {
    expect(stateFromSearch("?state=ct").key).toBe("ct");
    expect(stateFromSearch("?state=ny").key).toBe("pa");
  });
});

describe("Virginia", () => {
  const va = STATES.va, YEARS_VA = [2023, 2024, 2025, 2026];
  test("its own filters: rural is the opposite of urban, and dark uses VDOT's words", () => {
    const sql = (flags: string) => whereSql(parseState(`?state=va&flags=${flags}`, YEARS_VA, va), va);
    expect(sql("drowsy,unbelted,rural")).toBe("drowsy = 1 and unbelted = 1 and urban = 0");
    expect(sql("dark")).toContain("'Darkness - Road Not Lighted'");
    expect(whereSql(parseState("?sev=killed,serious", YEARS_VA, va), va)).toBe("severity in ('Fatal Injury', 'Severe Injury')");
  });
  test("a city isn't called a county, and a county isn't called one twice", () => {
    expect(["Fairfax City", "Fairfax County", "Bucks"].map(countyName)).toEqual(["Fairfax City", "Fairfax County", "Bucks County"]);
  });
  test("totals that include 2025 or later mention the new damage rule", () => {
    expect(unfinishedNote(va, [2026], { from: 2020, to: 2024 })).toBe("");
    expect(unfinishedNote(va, [2026], { from: 2020, to: 2025 })).toContain("$3,000");
    expect(unfinishedNote(STATES.pa, [2025], { from: 2020, to: 2025 })).toBe(" *2025 is preliminary.");
  });
  test("a hot spot explains VDOT's node", () => {
    expect(spotRule({ from: 2022, to: 2026, all_from: 2017, radius_m: 76, method: "node", spots: [] })).toContain("within 250 feet");
  });
});

describe("Maine", () => {
  const me = STATES.me, YEARS_ME = [2022, 2023, 2024, 2025, 2026];
  test("its own filters: animals, and dark in MaineDOT's words", () => {
    const sql = (search: string) => whereSql(parseState(search, YEARS_ME, me), me);
    expect(sql("?flags=moose_related,animal_related,rural")).toBe("moose_related = 1 and animal_related = 1 and urban = 0");
    expect(sql("?flags=dark")).toContain("'Dark - Not Lighted'");
    expect(sql("?sev=killed")).toBe("severity in ('Fatal Injury (K)')");
    expect(sql("?flags=alcohol_related,distracted")).toBe(sql("")); // not in Maine's data
  });
  test("the CSV download asks only for columns Maine's files have", () => {
    const columns = (us = me) => csvColumns(us).map(([column]) => column);
    expect(columns()).not.toContain("vehicle_count");
    expect(columns()).toContain("serious_injury_count");
    expect(columns(STATES.va)).toContain("vehicle_count");
    expect(columns(STATES.md)).not.toContain("weather1"); // nor Maryland's: it has no weather
  });
  test("moose is a filter in Vermont, Maine and Colorado, any animal in the last two and California, and elk only in Colorado", () => {
    const having = (flag: string) => Object.values(STATES).filter((us) => us.flags.includes(flag)).map((us) => us.key);
    expect(having("moose_related")).toEqual(["vt", "me", "co"]);
    expect(having("animal_related")).toEqual(["me", "co", "ca"]);
    expect(having("elk_related")).toEqual(["co"]);
  });
  test("a hot spot explains MaineDOT's own number, not Virginia's 250 feet", () => {
    const rule = spotRule({ from: 2022, to: 2026, all_from: 2016, radius_m: 0, method: "primary", spots: [] });
    expect(rule).toContain("MaineDOT");
    expect(rule).not.toContain("VDOT");
  });
});

describe("Delaware", () => {
  test("shows no crash number, because Delaware publishes none", () => {
    const codes = wordsAsCodes({ severity: ["Fatality Crash"] }, { rows: [["county", "Kent", "Kent"], ["town", "Outside a town (Kent)", "Outside a town"]] });
    const card = crashCard(codes, { crn: "2024-00001", severity: "Fatality Crash", county: "Kent", municipality: "Outside a town (Kent)" }, 2024, 2025, "DSHS", false);
    expect(card.title).toBe("Someone was killed (Fatality Crash)");
    expect(card.lines[1]).toBe("Outside a town, Kent County");
    expect(card.footer.join()).not.toContain("00001");
  });
  test("only filters by what its data has", () => {
    const s = parseState("?state=de&flags=wet_road,deer_related,speeding_related&sev=serious,killed", [2024, 2025], STATES.de);
    expect(whereSql(s, STATES.de)).toBe("severity in ('Fatality Crash') and wet_road = 1 and deer_related = 1");
  });
});

describe("Maryland", () => {
  const md = STATES.md, YEARS_MD = [2022, 2023, 2024, 2025, 2026];
  test("only offers filters that mean the same before and after the new crash report of 2024", () => {
    const s = parseState("?state=md&flags=dark,deer_related,intersection,interstate,alcohol_related&sev=killed,serious", YEARS_MD, md);
    expect(whereSql(s, md)).toBe("severity in ('Fatal Crash') and illumination in ('Dark - Lighted', 'Dark - Not Lighted', 'Dark - Unknown Lighting') and deer_related = 1");
  });
  test("Baltimore City and Baltimore County keep their own names", () => {
    expect(["Baltimore City", "Baltimore County", "Prince George's"].map(countyName)).toEqual(["Baltimore City", "Baltimore County", "Prince George's County"]);
  });
  test("searching for just Baltimore asks which one", () => {
    const names = (...all: string[]) => new Map(all.map((name) => [name, { name }]));
    expect(twoPlaces(" baltimore ", names("Baltimore City", "Baltimore County", "Kent County"))).toEqual(["Baltimore City", "Baltimore County"]);
    expect(twoPlaces("Baltimore City", names("Baltimore City", "Baltimore County"))).toEqual([]);
    expect(twoPlaces("york", names("York City, York County", "York County"))).toEqual([]); // Pennsylvania: unchanged
  });
  test("a hot spot counts crashes, not people, and says how", () => {
    const codes = wordsAsCodes({ collision_type: ["Angle"] }, { rows: [["county", "Baltimore City", "Baltimore City"]] });
    const spot = { rank: 1, name: "ORLEANS ST & GAY ST", county: "Baltimore City", municipality: "", lon: -76.6, lat: 39.3, crashes: 4, deaths: 1, injuries: 2, crashes_all_years: 4, types: [["Angle", 2]] as [string, number][] };
    const card = spotCard(codes, { from: 2024, to: 2026, all_from: 2024, radius_m: 76, method: "near", spots: [spot] }, spot, [2026], md);
    expect(card.lines).toEqual(["Baltimore City", "#1 of the 1 intersections with the most crashes in 2024–2026.",
      "2024–2026: 4 crashes · 1 fatal crash · 2 injury crashes.", "Most common kinds of crash: Angle 50%."]);
    expect(card.footer[0]).toContain("within 250 feet");
  });
  test("a typed address that already ends in MD isn't given a second one", () => {
    expect(new URL(finderUrl("100 N Holliday St, Baltimore, MD", md, "x")).searchParams.get("address")).toBe("100 N Holliday St, Baltimore, MD");
    expect(new URL(finderUrl("100 N Holliday St, Baltimore", md, "x")).searchParams.get("address")).toBe("100 N Holliday St, Baltimore, MD");
  });
});

describe("Utah", () => {
  const ut = STATES.ut, YEARS_UT = [2021, 2022, 2023, 2024, 2025];
  test("has its own filters, and leaves out the ones whose numbers jump", () => {
    const s = parseState("?state=ut&flags=impaired,wild_animal,train,transit,hit_run,work_zone&sev=serious", YEARS_UT, ut);
    expect(whereSql(s, ut)).toBe("severity in ('Suspected Serious Injury') and impaired = 1 and wild_animal = 1 and train = 1 and transit = 1");
    expect(stateFromSearch("?state=ut").key).toBe("ut");
  });
  test("a card has plain words, and says that 2025 stops early instead of promising updates", () => {
    const codes = wordsAsCodes({ severity: ["Possible Injury"], collision_type: ["Single Vehicle"] });
    const card = crashCard(codes, { crn: "5", severity: "Possible Injury", collision_type: "Single Vehicle" }, 2025, [2025], ut.agency, true, ut.stopped);
    expect([card.title, card.lines[1], card.footer]).toEqual(["Someone may have been hurt (Possible Injury)", "Single Vehicle",
      ["UDOT crash number 5", "2025 is not complete: UDOT's public file stops on August 4, 2025."]]);
    expect(unfinishedNote(ut, [2025], { from: 2021, to: 2025 })).toBe(" *2025 is not complete: UDOT's public file stops on August 4, 2025.");
    expect(unfinishedNote(ut, [2025], { from: 2021, to: 2024 })).toBe("");
  });
  test("is in the West, so the all-states map doesn't open on it", () => {
    expect(REGIONS.West).toContain("ut");
    expect(Object.values(STATES).filter((us) => us.key !== "ut" && us.bounds[1][0] > -100).some((us) => REGIONS.West.includes(us.key))).toBe(false);
  });
  test("a typed address that already ends in UT isn't given a second one", () => {
    expect(new URL(finderUrl("350 N State St, Salt Lake City, UT", ut, "x")).searchParams.get("address")).toBe("350 N State St, Salt Lake City, UT");
    expect(new URL(finderUrl("350 N State St, Salt Lake City", ut, "x")).searchParams.get("address")).toBe("350 N State St, Salt Lake City, UT");
  });
});

describe("New Hampshire (fatal crashes only)", () => {
  test("has no page of its own, and lists say what it leaves out", () => {
    expect(stateFromSearch("?state=nh").key).toBe("pa");
    expect(listName(STATES.nh)).toBe("New Hampshire (fatal crashes only)");
    expect(listName(STATES.ny)).toBe("New York");
  });
  test("its dots show zoomed out, because it has no hexagons; other states' only where hexagons end", () => {
    expect(dotLayer(STATES.nh, "x").minzoom).toBe(0);
    expect(dotLayer(STATES.ny, "x").minzoom).toBe(13);
  });
  test("a dot names the federal file, and the newest year is preliminary", () => {
    const card = crashCard(wordsAsCodes({ county: ["Coos"] }), { crn: "330001", severity: "killed", county: "Coos", fatal_count: 1 }, 2024, [2024], STATES.nh.agency);
    expect([card.title, card.lines[1]]).toEqual(["Someone was killed", "Coos County"]);
    expect(titleCase("US-3 & SR-101A")).toBe("US-3 & SR-101A");
    expect(card.footer[0]).toBe("U.S. NHTSA (FARS) crash number 330001");
    expect(card.footer[1]).toContain("preliminary");
  });
});

describe("Rhode Island (fatal crashes only)", () => {
  test("has no page of its own, and never looks like a complete state", () => {
    expect(stateFromSearch("?state=ri").key).toBe("pa");
    expect(listName(STATES.ri)).toBe("Rhode Island (fatal crashes only)");
    expect(dotLayer(STATES.ri, "x").minzoom).toBe(0); // no hexagons, so its dots show from far out
    expect(inState(STATES.ri, [-71.41, 41.82])).toBe(true); // Providence
  });
});

describe("Oregon", () => {
  const or = STATES.or, YEARS_OR = [2017, 2018, 2024, 2025];
  test("its own filters, in ODOT's words", () => {
    const sql = (search: string) => whereSql(parseState(search, YEARS_OR, or), or);
    expect(sql("?flags=dark,deer_related,rural")).toBe("illumination in ('Darkness - With Street Lights', 'Darkness - No Street Lights') and deer_related = 1 and urban = 0");
    expect(sql("?sev=serious,injury")).toBe("severity in ('Serious Injury', 'Non-Fatal Injury')");
    expect(sql("?flags=motorcycle,distracted")).toBe(sql("")); // only in ODOT's tables about vehicles and people
  });
  test("a crash card: plain words, and highways in capitals", () => {
    const codes = wordsAsCodes({ severity: ["Serious Injury"] }, { rows: [["county", "Lincoln", "Lincoln"], ["town", "Newport", "Newport"]] });
    const card = crashCard(codes, { crn: "1", severity: "Serious Injury", county: "Lincoln", municipality: "Newport", street: "OREGON COAST HWY (US 101)", serious_injury_count: 1 }, 2024, [2025], or.agency);
    expect(card.title).toBe("Someone was seriously hurt (Serious Injury)");
    expect(card.lines[1]).toBe("Oregon Coast Hwy (US 101) · Newport, Lincoln County");
    expect(["NE 82ND AVE & NE GLISAN ST", "SALMON RIVER HWY (OR 18)", "OR 99W", "NB EX DIVISION C6", "NF46", "MAIN ST OR OAK ST"].map(titleCase))
      .toEqual(["NE 82nd Ave & NE Glisan St", "Salmon River Hwy (OR 18)", "OR 99W", "NB Ex Division C6", "NF46", "Main St Or Oak St"]);
  });
  test("a typed address that already ends in OR isn't given a second one", () => {
    const asked = (text: string) => new URL(finderUrl(text, or, "x")).searchParams.get("address");
    expect(asked("1221 SW 4th Ave, Portland OR")).toBe("1221 SW 4th Ave, Portland OR");
    expect(asked("1221 SW 4th Ave, Portland")).toBe("1221 SW 4th Ave, Portland, OR");
  });
  test("a hot spot names ODOT, not PennDOT", () => {
    const spot = { rank: 1, name: "SE 82ND AVE & SE POWELL BLVD", county: "Multnomah", municipality: "Portland", lon: -122.6, lat: 45.5, crashes: 4, deaths: 1, serious_injuries: 2, crashes_all_years: 9, types: [] };
    const card = spotCard(wordsAsCodes({}), { from: 2021, to: 2025, all_from: 2007, radius_m: 150, spots: [spot] }, spot, [2025], or);
    expect(card.title).toBe("Hot spot: SE 82nd Ave & SE Powell Blvd");
    expect(card.footer[0]).toContain("ODOT marked");
    expect(card.footer.join()).not.toContain("PennDOT");
  });
  test("comparing years mentions every change in what Oregon counts", () => {
    expect([or.ruleChange, ...or.moreRuleChanges!].map((c) => c!.year).sort()).toEqual([2011, 2016, 2018, 2021]);
  });
});

describe("Colorado", () => {
  const byYear = { columns: ["year", "crashes", "deaths", "serious_injuries", "fatal_crashes", "not_on_map"],
    rows: [[2020, 1000, 1, 1, 1, 139], [2021, 1000, 1, 1, 1, 242], [2022, 1000, 1, 1, 1, 159], [2023, 1000, 1, 1, 1, 75]] };
  test("whole towns are colored when under 80% of the chosen years' crashes have a map point", () => {
    expect(poorlyMapped(byYear, [2021])).toBe(true);
    expect(poorlyMapped(byYear, [2021, 2022])).toBe(true); // 79.95%
    expect(poorlyMapped(byYear, [2020, 2021, 2022])).toBe(false);
    expect(poorlyMapped(byYear, [])).toBe(false); // no data for these years
  });
  test("a town's name says its county, and Denver is its own", () => {
    expect(townName({ name: "Outside a town", county: "Adams" })).toBe("Outside a town, Adams County");
    expect(townName({ name: "Denver", county: "Denver" })).toBe("Denver");
    expect(countyName("Denver, City and County")).toBe("Denver, City and County");
  });
  test("road names keep their capitals", () => {
    expect(titleCase("I-70 EB OFF RAMP & CR 18E")).toBe("I-70 EB Off Ramp & CR 18E");
    expect(titleCase("14TH ST SE")).toBe("14th St SE");
    expect(titleCase("MILL CR RD")).toBe("Mill Cr Rd"); // here it's "creek"
  });
  test("has its own page in the West, its own filters, and no crash numbers", () => {
    const co = stateFromSearch("?state=co");
    expect([co.key, REGIONS.West.includes(co.key)]).toEqual(["co", true]);
    expect(whereSql(parseState("?state=co&flags=elk_related,dark,distracted&sev=killed", [2025, 2026], co), co))
      .toBe("severity in ('Fatal Injury (K)') and elk_related = 1 and illumination in ('Dark - Lighted', 'Dark - Unlighted')");
    expect(csvColumns(co).map((c) => c[0])).not.toContain("crn");
    expect(inState(co, [-104.99, 39.74])).toBe(true); // Denver
    expect(new URL(finderUrl("200 E Colfax Ave, Denver", co, "x")).searchParams.get("address")).toBe("200 E Colfax Ave, Denver, CO");
  });
  test("its hot spots say why they start in 2024", () => {
    expect(spotRule({ from: 2024, to: 2026, all_from: 2024, radius_m: 76, method: "roads", spots: [] })).toContain("Only from 2024 on: before that, too many crashes at intersections have no map point");
  });
});

describe("California (colored towns, patchy reports)", () => {
  const ca = STATES.ca;
  test("filters use the data's own words and columns; no hot spots, crash numbers or vehicles", () => {
    const s = parseState("?flags=fog,highway,dark,motorcycle&sev=killed,serious", YEARS, ca);
    expect(whereSql(s, ca)).toBe("severity in ('Fatal') and fog = 1 and highway = 1 and illumination in ('Dark (street lights)', 'Dark (no street lights)', 'Dark (street lights not working)')");
    expect([ca.hotspots, ca.crnHeading]).toEqual([false, ""]);
    expect(csvColumns(ca).map(([c]) => c)).not.toContain("vehicle_count");
  });
  test("unfinished years say that deaths are too low; finished ones don't", () => {
    expect(unfinishedNote(ca, [2025, 2026], { from: 2022, to: 2026 })).toContain("deaths and injuries are too low");
    expect(unfinishedNote(ca, [2025, 2026], { from: 2020, to: 2024 })).toBe("");
    expect(ca.undercount).toContain("can't be compared");
  });
  test("a crash with no numbers yet never says that no one was hurt", () => {
    const card = crashCard(wordsAsCodes({ weather: ["Clear"] }), { crn: "2025-000001", severity: "Not recorded", street: "I-5 N/B", county: "", municipality: "" }, 2025, [2025, 2026], "CHP", false);
    expect(card.title).toBe("Unknown if anyone was hurt");
    expect(card.lines[1]).toBe("I-5 N/B");
    expect(card.footer[0]).toBe("Source: CHP. No crash number is shown.");
  });
  test("an address gets CA once", () => {
    expect(finderUrl("1300 Van Ness Ave, Fresno", ca, "x")).toContain("Fresno%2C+CA");
    expect(finderUrl("1300 Van Ness Ave, Fresno, CA", ca, "x")).not.toContain("CA%2C+CA");
  });
});
