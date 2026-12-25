import type { Money } from "@/lib/project-data";

const numberFormat = new Intl.NumberFormat("en-IE");
const dateFormat = new Intl.DateTimeFormat("en-IE", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

export const formatNumber = (value: number) => numberFormat.format(value);

export const formatDate = (value: string) =>
  dateFormat.format(new Date(`${value}T00:00:00Z`));

export const formatPercent = (basisPoints: number) => `${(basisPoints / 100).toFixed(2)}%`;

export const formatMoney = (money: Money) =>
  new Intl.NumberFormat("en-IE", {
    style: "currency",
    currency: money.currency,
    currencyDisplay: "narrowSymbol",
  }).format(money.minorUnits / 100);

const SMALL = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];

/** Small counts as words inside a sentence, as people write them. */
export const countWord = (value: number) => SMALL[value] ?? formatNumber(value);

/** Outcome and rule names as people say them: "fee_mismatch" -> "Fee mismatch". */
export const outcomeLabel = (value: string) => {
  const words = value.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
};
