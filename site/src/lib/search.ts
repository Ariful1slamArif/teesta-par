/** Forgiving search over Bangla and English spellings of place names. */
export function fold(s: string): string {
  return s.normalize("NFC").toLowerCase()
    .replace(/[শষ]/g, "স").replace(/ণ/g, "ন").replace(/[ড়ঢ়]|[ডঢ]\u09bc/g, "র").replace(/য়|য\u09bc/g, "য").replace(/ী/g, "ি").replace(/ূ/g, "ু").replace(/[ঁ\u09bc\u09cd]/g, "")
    .replace(/[^a-z\u0980-\u09ff]/g, "")
    .replace(/ee/g, "i").replace(/oo/g, "u").replace(/chh/g, "c").replace(/ch/g, "c").replace(/sh/g, "s").replace(/ph/g, "f").replace(/v/g, "b").replace(/(?<=[bdgjkpt])h/g, "").replace(/o/g, "a").replace(/(.)\1/g, "$1");
}
/** Fewest edits needed to turn `a` into the start of `b`. */
function edits(a: string, b: string): number {
  let row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    row = next;
  }
  return Math.min(...row);
}
export function rank<T>(query: string, list: T[], names: (x: T) => string[]): T[] {
  const q = fold(query); if (!q) return [];
  const slack = q.length >= 7 ? 2 : q.length >= 4 ? 1 : 0;
  const score = (x: T) => Math.min(...names(x).map((n, i) => {
    const f = fold(n), upazila = i > 1 ? 0.5 : 0;
    return (f === q ? 0 : f.startsWith(q) ? 1 : f.includes(q) ? 2 : (() => { const e = edits(q, f); return e <= slack ? 3 + e : 99; })()) + upazila;
  }));
  const s = list.map((x) => [score(x), x] as const).filter(([n]) => n < 99).sort((a, b) => a[0] - b[0]);
  const exact = s.filter(([n]) => n < 3);
  return (exact.length ? exact : s).map(([, x]) => x);
}
