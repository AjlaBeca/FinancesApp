<script lang="ts" module>
  export type PersonalExpense = {
    id: number;
    user_id: number;
    name: string;
    date: string;
    amount_cents: number;
  };

  export type PersonalTotal = {
    id: number;
    name: string;
    app_cents: number;
    extra_cents: number;
    total_cents: number;
    entries: PersonalExpense[];
    monthly: { date: string; total_cents: number }[];
  };
</script>

<script lang="ts">
  import Icon from './Icon.svelte';
  import Modal from './Modal.svelte';
  import TrendChart from './TrendChart.svelte';
  import { amount, api, dateLabel, formatMonth, money, toCents, today, trailingMonths } from './api';

  let { people, month, ready, loading, offline, changeMonth, refresh, notify }: {
    people: PersonalTotal[];
    month: string;
    ready: boolean;
    loading: boolean;
    offline: boolean;
    changeMonth: (month: string) => void;
    refresh: () => Promise<void>;
    notify: (message: string) => void;
  } = $props();

  let personId = $state<number | null>(null);
  const person = $derived(people.find(p => p.id === personId) ?? people[0]);
  let chartRange = $state(3);
  const firstChartDate = $derived(trailingMonths(chartRange, month).start.slice(0, 7));
  const chartMonths = $derived(person?.monthly.filter(period => period.date >= firstChartDate) ?? []);
  const previousDate = $derived(trailingMonths(2, month).start.slice(0, 7));
  const previousMonth = $derived(person?.monthly.find(period => period.date === previousDate));
  const difference = $derived(previousMonth ? person.total_cents - previousMonth.total_cents : 0);
  let dialog = $state<'expense' | 'delete' | null>(null);
  let editing = $state<PersonalExpense | null>(null);
  let name = $state(''), dateText = $state(''), euros = $state(''), error = $state('');
  let busy = $state(false);
  let datePicker = $state<HTMLInputElement>();
  const dateId = $props.id();

  function displayDate(isoDate: string) {
    return isoDate.split('-').reverse().join('/');
  }

  function expenseDate() {
    const parts = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(dateText.trim());
    if (!parts) return null;
    const [, day, month, year] = parts;
    const isoDate = `${year}-${month.padStart(2, '0')}-${day.padStart(2, '0')}`;
    const parsed = new Date(isoDate + 'T12:00:00Z');
    return year !== '0000' && Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === isoDate
      ? isoDate
      : null;
  }

  function showCalendar() {
    if (!datePicker) return;
    datePicker.value = expenseDate() ?? '';
    datePicker.showPicker();
  }

  function openExpense(entry: PersonalExpense | null = null) {
    const now = today();
    editing = entry;
    name = entry?.name ?? '';
    dateText = displayDate(entry?.date ?? (now.startsWith(month + '-') ? now : month + '-01'));
    euros = entry ? amount(entry.amount_cents) : '';
    error = '';
    dialog = 'expense';
  }

  function close() {
    if (!busy) dialog = null;
  }

  async function save(event: SubmitEvent) {
    event.preventDefault();
    if (busy || offline || !person) return;
    error = '';
    busy = true;
    try {
      const cents = toCents(euros.replace(',', '.'));
      if (!name.trim()) throw new Error('Enter a name for this expense.');
      if (cents <= 0 || cents > 100_000_000) throw new Error('Enter an amount between €0.01 and €1,000,000.');
      const date = expenseDate();
      if (!date) throw new Error('Enter a valid date in DD/MM/YYYY format.');
      await api(editing ? `/personal-expenses/${editing.id}` : '/personal-expenses', editing ? 'PUT' : 'POST',
        { user_id: person.id, name: name.trim(), date, amount_cents: cents });
      dialog = null;
      await refresh();
      notify(date.startsWith(month + '-') ? 'Expense saved.' : `Expense saved in ${formatMonth(date.slice(0, 7))}.`);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }

  function askDelete(entry: PersonalExpense) {
    editing = entry;
    error = '';
    dialog = 'delete';
  }

  async function deleteExpense() {
    if (busy || offline || !editing) return;
    error = '';
    busy = true;
    try {
      await api(`/personal-expenses/${editing.id}?confirm=true`, 'DELETE');
      dialog = null;
      await refresh();
      notify('Expense deleted.');
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
</script>

{#if person}
  <div class="section-toolbar personal-toolbar">
    <div class="tabs" role="group" aria-label="Select person">
      {#each people as member (member.id)}
        <button class:active={person.id === member.id} aria-pressed={person.id === member.id}
          onclick={() => personId = member.id}>
          <Icon name="person" size={16}/>{member.name}
        </button>
      {/each}
    </div>
    <button class="button primary" disabled={!ready || offline || busy} onclick={() => openExpense()}>
      <Icon name="plus" size={17}/>Add expense
    </button>
  </div>

  {#if ready}
    <section class="card monthly-total" aria-label={`${person.name}'s spending in ${formatMonth(month)}`}>
      <div class="total">
        <span>Total spending</span>
        <strong>{money(person.total_cents)}</strong>
      </div>
      <dl>
        <div><dt>Share from Finances</dt><dd>{money(person.app_cents)}</dd></div>
        <div><dt>Additional expenses</dt><dd>{money(person.extra_cents)}</dd></div>
      </dl>
    </section>

    <section class="card monthly-comparison" aria-label={`${person.name}'s monthly spending comparison`}>
      <div class="card-heading">
        <div>
          <h2>Spending by month</h2>
          {#if previousMonth && person.total_cents > 0}
            <p>
              {#if month === today().slice(0, 7)}<span>This month so far · </span>{/if}
              {difference === 0 ? 'Same spending as' : `${money(Math.abs(difference))} ${difference > 0 ? 'more' : 'less'} than`}
              {formatMonth(previousMonth.date)}
            </p>
          {/if}
        </div>
        <select class="comparison-period" aria-label="Spending chart period" bind:value={chartRange}>
          <option value={3}>Last 3 months</option>
          <option value={6}>Last 6 months</option>
          <option value={12}>Last year</option>
        </select>
      </div>
      {#if chartMonths.length}
        <TrendChart data={chartMonths} compact selectedDate={month} onclick={changeMonth}/>
      {:else}
        <p class="comparison-empty muted">No recorded spending in this range.</p>
      {/if}
    </section>

    <section class="card">
      <div class="card-heading">
        <div>
          <h2>Additional expenses</h2>
          <p>These entries only count here, toward {person.name}’s total.</p>
        </div>
      </div>
      {#if person.entries.length}
        <ul class="expenses">
          {#each person.entries as entry (entry.id)}
            <li>
              <div class="expense-name"><strong>{entry.name}</strong><time datetime={entry.date}>{dateLabel(entry.date)}</time></div>
              <b class="numeric">{money(entry.amount_cents)}</b>
              <div class="row-actions">
                <button class="icon-button" aria-label={`Edit ${entry.name}`} disabled={offline || busy} onclick={() => openExpense(entry)}><Icon name="edit" size={17}/></button>
                <button class="icon-button danger" aria-label={`Delete ${entry.name}`} disabled={offline || busy} onclick={() => askDelete(entry)}><Icon name="trash" size={17}/></button>
              </div>
            </li>
          {/each}
        </ul>
      {:else}
        <div class="no-expenses">No additional expenses this month.</div>
      {/if}
    </section>
  {/if}
{/if}

{#if loading && !ready}
  <div class="loading-state" role="status"><div class="loading-dot"></div><h2>Loading personal totals…</h2></div>
{/if}

{#if dialog === 'expense' && person}
  <Modal title={editing ? 'Edit additional expense' : 'Add additional expense'} subtitle={`For ${person.name}’s personal total`} {close}>
    <form class="entry-form" onsubmit={save}>
      {#if error}<div class="error-banner" role="alert">{error}</div>{/if}
      <label>Expense name<input required maxlength="120" placeholder="Rent, trip, card payment…" bind:value={name}/></label>
      <div class="form-row">
        <label>Amount (€)<input type="text" inputmode="decimal" placeholder="0.00" required bind:value={euros}/></label>
        <div class="date-field">
          <label for={dateId}>Date</label>
          <div class="date-control">
            <input id={dateId} type="text" placeholder="DD/MM/YYYY" maxlength="10" autocomplete="off" required bind:value={dateText}/>
            <input class="calendar-input" type="date" min="0001-01-01" max="9999-12-31" aria-hidden="true" tabindex="-1" bind:this={datePicker}
              onchange={(event) => { if (event.currentTarget.value) dateText = displayDate(event.currentTarget.value); }}/>
            {#if typeof datePicker?.showPicker === 'function'}
              <button type="button" class="icon-button calendar-button" aria-label="Open calendar" onclick={showCalendar}><Icon name="calendar" size={17}/></button>
            {/if}
          </div>
        </div>
      </div>
      <div class="modal-actions">
        <button class="button" type="button" disabled={busy} onclick={close}>Cancel</button>
        <button class="button primary" disabled={busy || offline}>{busy ? 'Saving…' : 'Save expense'}</button>
      </div>
    </form>
  </Modal>
{:else if dialog === 'delete' && editing}
  <Modal title="Delete additional expense?" {close}>
    <div class="confirmation-content">
      <p>Delete “{editing.name}” ({money(editing.amount_cents)}) from {formatMonth(editing.date.slice(0, 7))}?</p>
      {#if error}<div class="error-banner" role="alert">{error}</div>{/if}
      <div class="modal-actions">
        <button class="button" disabled={busy} onclick={close}>Cancel</button>
        <button class="button destructive" disabled={busy || offline} onclick={deleteExpense}>{busy ? 'Deleting…' : 'Delete expense'}</button>
      </div>
    </div>
  </Modal>
{/if}

<style>
  .date-field { display: grid; align-content: start; gap: 8px; min-width: 0; }
  .date-control { position: relative; }
  .date-control input[type='text'] { width: 100%; padding-right: 36px; }
  .calendar-input { position: absolute; inset: auto 0 0 auto; width: 1px; height: 1px; padding: 0; border: 0; opacity: 0; pointer-events: none; }
  .calendar-button { position: absolute; top: 50%; right: 7px; transform: translateY(-50%); }
  .monthly-total { display: grid; grid-template-columns: 1.15fr 1fr; margin-bottom: 22px; }
  .monthly-comparison { margin-bottom: 22px; padding-bottom: 12px; }
  .monthly-comparison .card-heading { flex-wrap: wrap; gap: 12px; }
  .comparison-period { width: auto; height: 36px; padding-block: 0; font-size: 13px; }
  .comparison-empty { margin: 0 23px 10px; font-size: 13px; }
  .total { display: grid; align-content: center; gap: 8px; padding: 24px; background: var(--green-light); }
  .total span { color: var(--green); font-size: 13px; font-weight: 600; }
  .total strong { font-size: clamp(29px, 5vw, 44px); font-weight: 600; letter-spacing: -.035em; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
  dl { display: grid; align-content: center; padding: 8px 23px; margin: 0; }
  dl div { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 6px 12px; padding: 13px 0; }
  dl div + div { border-top: 1px solid var(--line); }
  dt, .no-expenses { color: var(--muted); font-size: 13px; }
  dd { margin: 0; font-size: 16px; font-weight: 600; font-variant-numeric: tabular-nums; }
  .expenses { list-style: none; margin: 0; padding: 0; }
  .expenses li { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: center; gap: 12px; padding: 13px 23px; border-top: 1px solid var(--line); font-size: 13px; }
  .expense-name { display: grid; gap: 4px; overflow-wrap: anywhere; }
  .expense-name time { color: var(--muted); font-size: 12px; }
  .no-expenses { padding: 22px 23px; border-top: 1px solid var(--line); }
  .confirmation-content .error-banner { margin-top: 14px; }
  @media (max-width: 760px) {
    .personal-toolbar { flex-wrap: nowrap; align-items: center; }
    .personal-toolbar .tabs { width: auto; }
    .personal-toolbar > .button { margin: 0; flex-shrink: 0; }
    .monthly-total { grid-template-columns: 1fr; }
    .total { padding: 18px; }
    dl { padding-inline: 18px; }
    .expenses li, .no-expenses { padding-inline: 18px; }
    .expenses li { gap: 8px; }
  }
</style>
