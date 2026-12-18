/**
 * Purpose: load KNIME CSV outputs, coerce numbers, and fail visibly if a file is missing.
 * Generative AI: Claude (Cursor) drafted this file; values come unchanged from the workflow.
 */

import { AGE_ORDER } from "./constants.js";

function requireColumns(rows, columns, file) {
  if (!rows.length) throw new Error(`${file} is empty.`);
  const missing = columns.filter((col) => !(col in rows[0]));
  if (missing.length) throw new Error(`${file} is missing columns: ${missing.join(", ")}`);
}

function num(value) {
  if (value === "" || value === null || value === undefined) return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

export async function loadData() {
  const [
    shareByYear,
    annualTotals,
    ageStory,
    ageCompare,
    vehicle,
    vehicleByAge,
    seasonAvg,
    seasonByYear
  ] = await Promise.all([
    d3.csv("data/pedestrian_share_by_year.csv"),
    d3.csv("data/annual_totals.csv"),
    d3.csv("data/age_story_2021.csv"),
    d3.csv("data/age_2021.csv"),
    d3.csv("data/vehicle_2016_2021.csv"),
    d3.csv("data/vehicle_by_age_2016_2021.csv"),
    d3.csv("data/season_2011_2019.csv"),
    d3.csv("data/season_by_year.csv")
  ]);

  requireColumns(shareByYear, ["Calendar year", "admission_share_pct", "bed_day_share_pct"], "pedestrian_share_by_year.csv");
  requireColumns(ageStory, ["Age group", "ped_admissions", "ped_bed_days", "population"], "age_story_2021.csv");
  requireColumns(vehicle, ["Counterparty", "Hospitalisations", "bed_days_per_case"], "vehicle_2016_2021.csv");
  requireColumns(seasonAvg, ["season", "ped_index", "all_index"], "season_2011_2019.csv");

  const years = shareByYear.map((d) => ({
    year: +d["Calendar year"],
    admissions: num(d.Hospitalisations),
    bedDays: num(d["Bed days"]),
    admissionShare: num(d.admission_share_pct),
    bedDayShare: num(d.bed_day_share_pct),
    bedDayShareExclDied: num(d.bed_day_share_excl_died_pct),
    bedDaysPerCase: num(d.bed_days_per_case)
  }));

  const totals = annualTotals.map((d) => ({
    year: +d["Calendar year"],
    admissions: num(d["Sum(Hospitalisations)"]),
    bedDays: num(d["Sum(Bed days)"])
  }));

  const age = AGE_ORDER.map((group) => {
    const row = ageStory.find((d) => d["Age group"] === group);
    if (!row) throw new Error(`age_story_2021.csv has no row for ${group}`);
    return {
      age: group,
      roadAdmissions: num(row.Hospitalisations),
      roadBedDays: num(row["Bed days"]),
      admissions: num(row.ped_admissions),
      bedDays: num(row.ped_bed_days),
      shareOfAgeRoadInjuries: num(row.ped_share_of_age_pct),
      bedDaysPerCase: num(row.ped_bed_days_per_case),
      population: num(row.population),
      admissionRate: num(row.ped_admissions_per_100k),
      bedDayRate: num(row.ped_bed_days_per_100k)
    };
  });

  const pedAdmissions = d3.sum(age, (d) => d.admissions);
  const pedBedDays = d3.sum(age, (d) => d.bedDays);
  const nationalPop = d3.sum(age, (d) => d.population);

  age.forEach((d) => {
    d.caseShare = (d.admissions / pedAdmissions) * 100;
    d.bedDayShare = (d.bedDays / pedBedDays) * 100;
  });

  const allAges = {
    admissions: pedAdmissions,
    bedDays: pedBedDays,
    admissionRate: (pedAdmissions / nationalPop) * 100000,
    bedDayRate: (pedBedDays / nationalPop) * 100000,
    bedDaysPerCase: pedBedDays / pedAdmissions,
    shareOfAgeRoadInjuries: (pedAdmissions / d3.sum(age, (d) => d.roadAdmissions)) * 100
  };

  const driverByAge = new Map(
    ageCompare
      .filter((d) => d["Road user"] === "Car driver")
      .map((d) => [d["Age group"], num(d.bed_days_per_case)])
  );

  const vehicles = vehicle.map((d) => ({
    vehicle: d.Counterparty,
    admissions: num(d.Hospitalisations),
    bedDays: num(d["Bed days"]),
    bedDaysPerCase: num(d.bed_days_per_case),
    caseShare: num(d.case_share_pct),
    bedDayShare: num(d.bed_day_share_pct)
  }));

  const vehiclesByAge = vehicleByAge.map((d) => ({
    age: d["Age group"],
    vehicle: d.Counterparty,
    admissions: num(d.Hospitalisations),
    bedDays: num(d["Bed days"]),
    bedDaysPerCase: num(d.bed_days_per_case)
  }));

  const seasons = seasonAvg.map((d) => ({
    season: d.season,
    admissions: num(d.Hospitalisations),
    pedAdmissions: num(d.ped_admissions),
    pedShare: num(d.ped_share_pct),
    pedIndex: num(d.ped_index),
    allIndex: num(d.all_index)
  }));

  const seasonsYear = seasonByYear.map((d) => ({
    year: +d["Calendar year"],
    season: d.season,
    admissions: num(d.Hospitalisations),
    pedAdmissions: num(d.ped_admissions),
    pedShare: num(d.ped_share_pct)
  }));

  const hero = totals.find((d) => d.year === 2021);
  const bedsPerDay = hero.bedDays ? hero.bedDays : null;
  const year2021 = years.find((d) => d.year === 2021);

  return {
    years,
    totals,
    age,
    allAges,
    driverByAge,
    vehicles,
    vehiclesByAge,
    seasons,
    seasonsYear,
    hero: {
      year: 2021,
      nationalAdmissions: hero.admissions,
      nationalBedDays: hero.bedDays,
      pedestrianAdmissions: year2021.admissions,
      pedestrianBedDays: year2021.bedDays,
      admissionShare: year2021.admissionShare,
      bedDayShare: year2021.bedDayShare,
      bedsPerDay: year2021.bedDays / 365
    }
  };
}
