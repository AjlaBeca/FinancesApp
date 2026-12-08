export type Row = Record<string, any>;
export async function api(path: string, method = 'GET', body?: unknown): Promise<any> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined
  });
  if (!response.ok) {
    let data: any;
    try { data = await response.json(); } catch { throw new Error('The server is unavailable. Check your connection and try again.'); }
    throw new Error(Array.isArray(data.detail) ? data.detail.map((d: any) => `${d.loc.slice(1).join(' ')}: ${d.msg}`).join('; ') : data.detail || 'Unable to complete the request.');
  }
  return response.json();
}
export const money = (value = 0) => new Intl.NumberFormat('en-IE', { style: 'currency', currency: 'EUR' }).format(value / 100);
export function toCents(value: string | number): number {
  const text = String(value).trim();
  if (!/^\d+(\.\d{0,2})?$/.test(text)) throw new Error('Enter a positive amount with at most two decimal places.');
  const [whole, fraction = ''] = text.split('.');
  return Number(whole) * 100 + Number(fraction.padEnd(2, '0'));
}
export const amount = (value: number) => `${Math.floor(value / 100)}.${String(value % 100).padStart(2, '0')}`;
export function quantityStepMinimum(quantity: string | number | undefined) {
  // The number input steps from its minimum, so keep valid fractions on the step grid.
  const fraction = /\.(\d{1,4})$/.exec(String(quantity))?.[1];
  return Number(`0.${fraction ?? '0'}`) || 1;
}
export function today() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
export const dateLabel = (value: string, weekday = false) => new Date(value + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', ...(weekday ? { weekday: 'short' } : {}) });
export function shiftDate(value: string, days: number) {
  const date = new Date(value + 'T12:00:00Z');
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}
export function formatDateRange(start: string, end: string, year = false) {
  if (!start || !end || start > end) return '';
  const format = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', ...(year ? { year: 'numeric' } : {}) });
  const from = new Date(start + 'T12:00:00');
  return start === end ? format.format(from) : format.formatRange(from, new Date(end + 'T12:00:00'));
}
export function monthRange(value: string) {
  const [y, m] = value.split('-').map(Number);
  return { start: `${value}-01`, end: `${value}-${new Date(y, m, 0).getDate()}` };
}
export const formatMonth = (value: string, month: 'long' | 'short' = 'long') =>
  new Date(value + '-01T12:00:00').toLocaleDateString('en-GB', { month, year: 'numeric' });
export function trailingMonths(count: number, through = today()) {
  const current = through.slice(0, 7);
  const first = new Date(current + '-01T12:00:00');
  first.setMonth(first.getMonth() - count + 1);
  return {
    start: `${first.getFullYear()}-${String(first.getMonth() + 1).padStart(2, '0')}-01`,
    end: monthRange(current).end
  };
}
export function categoryPath(id: number, categories: Row[]): string {
  const c = categories.find(c => c.id === id);
  return c ? (c.parent_id ? categoryPath(c.parent_id, categories) + ' / ' : '') + c.name : '';
}
