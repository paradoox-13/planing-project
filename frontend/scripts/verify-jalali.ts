/**
 * اعتبارسنجی تبدیل شمسی/میلادی در برابر تقویم فارسی Intl.
 * اجرا: node scripts/verify-jalali.ts
 */
import {
  formatJalaliNumeric,
  gregorianToJalali,
  isLeapJalaliYear,
  isoToJalali,
  jalaliMonthLength,
  jalaliToGregorian,
  jalaliToIso,
  parseJalaliInput,
  toLatinDigits,
} from "../src/lib/jalali.ts";

const formatter = new Intl.DateTimeFormat("en-US-u-ca-persian", {
  year: "numeric",
  month: "numeric",
  day: "numeric",
  timeZone: "UTC",
});

function intlJalali(date: Date) {
  const parts = formatter.formatToParts(date);
  const get = (type: string) => Number(parts.find((part) => part.type === type)?.value ?? 0);
  return { jy: get("year"), jm: get("month"), jd: get("day") };
}

let checked = 0;
const failures: string[] = [];

// بازه وسیع: ۱۹۹۰ تا ۲۰۴۰ میلادی، روز به روز
const start = Date.UTC(1990, 0, 1);
const end = Date.UTC(2040, 11, 31);
const DAY = 86_400_000;

for (let time = start; time <= end; time += DAY) {
  const date = new Date(time);
  const expected = intlJalali(date);
  const actual = gregorianToJalali(
    date.getUTCFullYear(),
    date.getUTCMonth() + 1,
    date.getUTCDate(),
  );
  checked += 1;

  if (actual.jy !== expected.jy || actual.jm !== expected.jm || actual.jd !== expected.jd) {
    failures.push(
      `G→J ${date.toISOString().slice(0, 10)}: ${JSON.stringify(actual)} ≠ ${JSON.stringify(expected)}`,
    );
    if (failures.length > 5) break;
  }

  // رفت و برگشت
  const roundTrip = jalaliToGregorian(actual.jy, actual.jm, actual.jd);
  if (
    roundTrip.gy !== date.getUTCFullYear() ||
    roundTrip.gm !== date.getUTCMonth() + 1 ||
    roundTrip.gd !== date.getUTCDate()
  ) {
    failures.push(`J→G رفت و برگشت ناموفق برای ${date.toISOString().slice(0, 10)}`);
    if (failures.length > 5) break;
  }
}

// طول ماه‌ها و سال کبیسه
for (let jy = 1370; jy <= 1450; jy += 1) {
  let days = 0;
  for (let jm = 1; jm <= 12; jm += 1) days += jalaliMonthLength(jy, jm);

  const first = jalaliToGregorian(jy, 1, 1);
  const nextYear = jalaliToGregorian(jy + 1, 1, 1);
  const lengthByCalendar =
    (Date.UTC(nextYear.gy, nextYear.gm - 1, nextYear.gd) -
      Date.UTC(first.gy, first.gm - 1, first.gd)) /
    DAY;

  if (days !== lengthByCalendar) {
    failures.push(`طول سال ${jy}: ${days} ≠ ${lengthByCalendar}`);
  }
  if ((lengthByCalendar === 366) !== isLeapJalaliYear(jy)) {
    failures.push(`کبیسه بودن سال ${jy} ناسازگار است`);
  }
}

// نمونه‌های مشخص
const samples: Array<[string, string]> = [
  ["2026-11-30", "۱۴۰۵/۰۹/۰۹"],
  ["2024-03-20", "۱۴۰۳/۰۱/۰۱"],
  ["2021-03-21", "۱۴۰۰/۰۱/۰۱"],
];

for (const [iso, expected] of samples) {
  const actual = formatJalaliNumeric(iso);
  if (actual !== expected) failures.push(`نمونه ${iso}: ${actual} ≠ ${expected}`);
}

if (parseJalaliInput("۱۴۰۴/۰۹/۰۹")?.jy !== 1404) failures.push("پارس ارقام فارسی ناموفق");
if (parseJalaliInput("1404-09-09")?.jm !== 9) failures.push("پارس با خط تیره ناموفق");
if (parseJalaliInput("1404/13/01") !== null) failures.push("ماه ۱۳ باید نامعتبر باشد");
if (parseJalaliInput("1404/12/31") !== null && !isLeapJalaliYear(1404)) {
  failures.push("روز ۳۱ اسفند در سال غیرکبیسه باید نامعتبر باشد");
}
if (toLatinDigits("۱۴۰۴") !== "1404") failures.push("تبدیل ارقام فارسی ناموفق");
if (isoToJalali(jalaliToIso(1404, 9, 9))?.jm !== 9) failures.push("ISO رفت و برگشت ناموفق");

if (failures.length) {
  console.error("❌ خطا در تبدیل تاریخ:");
  for (const failure of failures.slice(0, 10)) console.error(" -", failure);
  process.exit(1);
}

console.log(`✅ تبدیل شمسی/میلادی معتبر است (${checked} روز بررسی شد، ۱۳۷۰ تا ۱۴۵۰).`);
