<script lang="ts">
  import { onMount } from 'svelte';
  import Icon from '$lib/Icon.svelte';
  import CategoryMark from '$lib/CategoryMark.svelte';
  import Modal from '$lib/Modal.svelte';
  import SpendingForm from '$lib/SpendingForm.svelte';
  import FoodForm from '$lib/FoodForm.svelte';
  import MealLog from '$lib/MealLog.svelte';
  import SimpleForm from '$lib/SimpleForm.svelte';
  import TrendChart from '$lib/TrendChart.svelte';
  import SpendingShares from '$lib/SpendingShares.svelte';
  import PersonalTotals, { type PersonalTotal } from '$lib/PersonalTotals.svelte';
  import PurchasePatterns from '$lib/PurchasePatterns.svelte';
  import TransactionTable from '$lib/TransactionTable.svelte';
  import { api, money, today, dateLabel, shiftDate, formatDateRange, monthRange, formatMonth, trailingMonths, categoryPath, type Row } from '$lib/api';
  const intervalRanges = {
    daily: { unit: 'days', initial: 30, choices: [7, 14, 30, 90] },
    weekly: { unit: 'weeks', initial: 12, choices: [4, 8, 12, 26] },
    monthly: { unit: 'months', initial: 12, choices: [3, 6, 12] }
  } as const;
  type Interval = keyof typeof intervalRanges;
  const intervals: Interval[] = ['daily', 'weekly', 'monthly'];
  const nav = [{id:'dashboard',label:'Overview',icon:'dashboard'},{id:'spending',label:'Spending',icon:'spending'},{id:'personal',label:'Personal totals',icon:'person'},{id:'food',label:'Food & meals',icon:'food'},{id:'analytics',label:'Analytics',icon:'analytics'},{id:'settlements',label:'Settlements',icon:'settlements'}];
  let page = $state('dashboard'), foodTab = $state('patterns'), settingsTab = $state('general');
  const initialMonth = today().slice(0,7);
  let month = $state(initialMonth), start = $state(monthRange(initialMonth).start), end = $state(monthRange(initialMonth).end);
  let personalMonth = $state(initialMonth);
  let personalData = $state<{ month: string; people: PersonalTotal[] }>({ month: '', people: [] });
  let category = $state(''), merchant = $state(''), payer = $state(''), person = $state(''), dayType = $state(''), allocation = $state(''), mealType = $state(''), search = $state('');
  let showFilters = $state(false), showArchived = $state(false), calendarView = $state(false), selectedDay = $state(''), granularity = $state<Interval>('monthly'), dark = $state(false), mobileNav = $state(false);
  let analyticsPeriod = $state('recent'), firstPurchaseDate = $state(''), lastPurchaseDate = $state('');
  let stackedSpending = $state(true);
  const rangeSettings = $derived(intervalRanges[granularity]);
  const currentYear = Number(initialMonth.slice(0, 4));
  const analyticsYears = $derived.by(() => {
    const first = Math.min(currentYear, Number(firstPurchaseDate.slice(0, 4)) || currentYear);
    const last = Math.max(currentYear, Number(lastPurchaseDate.slice(0, 4)) || currentYear);
    return Array.from({length: last - first + 1}, (_, i) => last - i);
  });
  let categories: Row[] = $state([]), merchants: Row[] = $state([]), transactions: Row[] = $state([]);
  let bootstrapReady = $state(false);
  let summary: Row | null = $state(null);
  let loadedGranularity = $state<Interval>('monthly');
  let loadedAnalyticsRange = $state('');
  let loadedPage = $state('');
  let settlements: Row = $state({balance:{amount_cents:0,from_user_id:2,to_user_id:1,ajla_cents:0},history:[]});
  let meals: Row[] = $state([]), prices: Row[] = $state([]);
  let purchasePatterns: Row[] = $state([]);
  let readyFoodTab = $state('');
  let patternPeriod = $state(0);
  const dataRequests = new Map<string, Promise<any>>();
  let appliedBootstrap: Row | undefined, appliedSettlements: Row | undefined;
  let contentScroll: HTMLDivElement;
  let pricePage = $state(1), pricePageSize = $state(10);
  const pricePageCount = $derived(Math.max(1, Math.ceil(prices.length / pricePageSize)));
  const currentPricePage = $derived(Math.min(pricePage, pricePageCount));
  const priceOffset = $derived((currentPricePage - 1) * pricePageSize);
  const visiblePrices = $derived(prices.slice(priceOffset, priceOffset + pricePageSize));
  $effect(() => { if (pricePage > pricePageCount) pricePage = pricePageCount; });
  let modal = $state(''), editing: Row | null = $state(null);
  let mealOptions = $state<Promise<[Row[], Row[]]> | null>(null);
  let confirmation: {title:string;message:string;run:()=>Promise<void>} | null = $state(null);
  let busy = $state(false), loading = $state(true), error = $state(''), toast = $state(''), offline = $state(false);
  let restoreFile: File | null = $state(null);
  let demoData = $state(false);
  let nextOddCentUserId = $state(1);
  let requestId = 0, toastTimer: ReturnType<typeof setTimeout>;
  const titles: Record<string,string> = {dashboard:'Household overview',spending:'Everyday spending',personal:'Personal totals',food:'Food & meals',analytics:'See the bigger picture.',settlements:'Keep things balanced.',settings:'Make yourself at home.'};
  const subtitles: Record<string,string> = {dashboard:'Monthly spending and your current shared balance.',spending:'The little purchases and the big picture, all in one place.',food:'Your meal log, repeat purchases, and item prices.',analytics:'Compare spending over time and see each person’s share.',settlements:'One shared life. One simple balance.',settings:'Your household, categories, and data. Just the essentials.'};
  const monthLabel = $derived(new Date(month+'-01T12:00:00').toLocaleDateString('en-GB',{month:'long',year:'numeric'}));
  const sectionName = $derived(nav.find(item => item.id === page)?.label ?? 'Settings');
  const selectedMonth = $derived(page === 'personal' ? personalMonth : month);
  const activeFilters = $derived([category,merchant,payer,person,dayType,allocation,mealType,search].filter(Boolean).length);
  const visibleTransactions = $derived(selectedDay ? transactions.filter(t=>t.date === selectedDay) : transactions);
  let spendingPage = $state(1);
  const spendingPageSize = 20;
  const spendingPageCount = $derived(Math.max(1, Math.ceil(visibleTransactions.length / spendingPageSize)));
  const currentSpendingPage = $derived(Math.min(spendingPage, spendingPageCount));
  const spendingOffset = $derived((currentSpendingPage - 1) * spendingPageSize);
  const pagedTransactions = $derived(visibleTransactions.slice(spendingOffset, spendingOffset + spendingPageSize));
  const spendingFilterKey = $derived(JSON.stringify([start,end,category,merchant,payer,person,dayType,allocation,search,showArchived,selectedDay]));
  $effect(() => { if (spendingFilterKey) spendingPage = 1; });
  $effect(() => { if (spendingPage > spendingPageCount) spendingPage = spendingPageCount; });

  const mealRows = $derived(meals.filter(meal => meal.date >= start && meal.date <= end && !!meal.archived === showArchived));
  const doughnut = $derived.by(() => {let current=0;return 'conic-gradient('+(summary?.categories?.length?summary.categories.map((c:Row)=>{const begin=current;current+=c.total_cents/Math.max(summary!.total_cents,1)*100;return `${c.color} ${begin}% ${current}%`;}).join(','):'var(--line) 0% 100%')+')';});
  const selectedRangeLabel = $derived(start===monthRange(month).start && end===monthRange(month).end?monthLabel:dateLabel(start)+' – '+dateLabel(end));
  const analyticsRangeLabel = $derived.by(() => {
    if (granularity !== 'monthly' || analyticsPeriod === 'custom') return formatDateRange(start, end, true);
    const from = start.slice(0, 7), to = end.slice(0, 7);
    return from === to ? formatMonth(from) : `${formatMonth(from, 'short')} – ${formatMonth(to, 'short')}`;
  });
  const mostExpensiveDay = $derived.by(() => summary?.weekdays?.reduce((best:Row,d:Row)=>d.average_cents>best.average_cents?d:best,{weekday:'—',average_cents:0}));
  function query() {const q=new URLSearchParams({start,end});for(const [key,value] of Object.entries({category_id:category,merchant_id:merchant,payer_id:payer,person_id:person,day_type:dayType,allocation,meal_type:mealType,search}))if(value)q.set(key,String(value));return q.toString();}
  function applyBootstrap(boot: Row) {
    if (boot === appliedBootstrap) return;
    appliedBootstrap = boot;
    demoData = boot.household.is_demo;
    nextOddCentUserId = boot.next_odd_cent_user_id;
    categories = boot.categories;
    merchants = boot.merchants;
    firstPurchaseDate = boot.first_purchase_date || '';
    lastPurchaseDate = boot.last_purchase_date || '';
    bootstrapReady = true;
  }
  function loadData(path: string) {
    const cached = dataRequests.get(path);
    if (cached) {
      dataRequests.delete(path);
      dataRequests.set(path, cached);
      return cached;
    }
    const request = api(path).catch(problem => {
      if (dataRequests.get(path) === request) dataRequests.delete(path);
      throw problem;
    });
    dataRequests.set(path, request);
    if (dataRequests.size > 40) dataRequests.delete(dataRequests.keys().next().value!);
    return request;
  }
  function loadPurchasePatterns() {
    const period = patternPeriod ? new URLSearchParams(trailingMonths(patternPeriod)).toString() : '';
    return loadData('/purchase-patterns' + (period ? '?' + period : ''));
  }
  async function refresh() {
    const id=++requestId;loading=true;error='';
    const requestedPage = page;
    const bootstrap = loadData('/bootstrap').then(boot => {
      if (id === requestId) applyBootstrap(boot);
    });
    const balance = loadData('/settlements').then(result => {
      if (id === requestId && result !== appliedSettlements) {
        appliedSettlements = result;
        settlements = result;
      }
    });
    const shared = Promise.all([bootstrap, balance]);
    try {
      const content = async () => {
        if (requestedPage === 'personal') {
          const requestedMonth = personalMonth;
          const result = await loadData('/personal-totals?' + new URLSearchParams({month: requestedMonth + '-01'}));
          if (id !== requestId) return;
          personalData = { month: requestedMonth, people: result.people };
          demoData = result.is_demo;
          offline = false;
          return;
        }
        if (requestedPage === 'food') {
          const requestedTab = foodTab;
          const request = requestedTab === 'patterns'
            ? loadPurchasePatterns()
            : loadData(requestedTab === 'prices' ? '/prices' : '/meals');
          if (requestedTab !== 'patterns') {
            // A failed preload is retried when the user opens the tab.
            void loadPurchasePatterns().catch(() => {});
          }
          const data = await request;
          if (id !== requestId) return;
          if (requestedTab === 'patterns') purchasePatterns = data;
          else if (requestedTab === 'prices') prices = data;
          else meals = data;
          readyFoodTab = requestedTab;
          return;
        }
        if (requestedPage === 'settings' || requestedPage === 'settlements') return;
        if (requestedPage === 'analytics') {
          await bootstrap;
          if (id !== requestId) return;
          if (analyticsPeriod !== 'custom') applyAnalyticsRange();
        }
        const q=query();
        const [tx, stats] = await Promise.all([
          requestedPage === 'analytics' ? null : loadData('/transactions?'+q+'&archived='+showArchived),
          loadData('/analytics/summary?'+q)
        ]);
        await shared;
        if(id!==requestId)return;
        if (tx) transactions = tx;
        summary = stats;
        loadedPage = requestedPage;
        if (requestedPage === 'analytics') {
          loadedGranularity = granularity;
          loadedAnalyticsRange = analyticsRangeLabel;
        }
      };
      await Promise.all([shared, content()]);
      if (id !== requestId) return;
      loadedPage = requestedPage;
      offline = false;
    }catch(e){if(id===requestId)error=(e as Error).message;}finally{if(id===requestId)loading=false;}
  }
  function notify(message:string){toast=message;clearTimeout(toastTimer);toastTimer=setTimeout(()=>toast='',4500);}
  function loadMealOptions() {
    mealOptions = Promise.all([loadData('/prices'), loadData('/transactions')]);
  }
  function open(kind:string,row:Row|null=null){
    if (kind === 'meals') loadMealOptions();
    editing=row;modal=kind;
  }
  function close(){modal='';editing=null;mealOptions=null;}
  function refreshAfterWrite() {
    dataRequests.clear();
    return refresh();
  }
  function refreshPersonalAfterWrite() {
    for (const path of dataRequests.keys()) {
      if (path.startsWith('/personal-totals?')) dataRequests.delete(path);
    }
    return refresh();
  }
  async function saved(){await refreshAfterWrite();close();notify('Saved. Everything is up to date.');}
  function setPage(id: string) {
    if (id !== page) contentScroll?.scrollTo(0, 0);
    if (id === 'food' && page !== 'food') {
      foodTab = 'patterns';
    }
    page=id;mobileNav=false;showArchived=false;showFilters=false;
    clearFilters(false);
    if (id === 'analytics') {
      analyticsPeriod = 'recent';
      granularity = 'monthly';
    }
  }
  function navigate(id: string, categoryId = '') {
    if (id === page && !categoryId) {
      mobileNav = false;
      return;
    }
    setPage(id);
    category = categoryId;
    showFilters = !!categoryId;
    location.hash = id;
    refresh();
  }
  function clearFilters(load=true){category='';merchant='';payer='';person='';dayType='';allocation='';mealType='';search='';selectedDay='';if(page!=='analytics')({start,end}=monthRange(month));if(load)refresh();}
  function applyAnalyticsRange() {
    const current = today();
    const through = lastPurchaseDate > current ? lastPurchaseDate : current;
    if (analyticsPeriod === 'recent' || analyticsPeriod.startsWith('range-')) {
      const count = analyticsPeriod === 'recent' ? rangeSettings.initial : Number(analyticsPeriod.slice(6));
      end = through;
      if (granularity === 'monthly') {
        start = trailingMonths(count, through).start;
      } else if (granularity === 'weekly') {
        const weekday = new Date(through + 'T12:00:00Z').getUTCDay();
        const sinceMonday = (weekday + 6) % 7;
        start = shiftDate(through, -sinceMonday - (count - 1) * 7);
      } else {
        start = shiftDate(through, 1 - count);
      }
    } else {
      start = analyticsPeriod + '-01-01';
      end = analyticsPeriod + '-12-31';
      if (through.startsWith(analyticsPeriod + '-')) end = through;
    }
    const first = firstPurchaseDate || current;
    const floor = granularity === 'monthly' ? first.slice(0, 7) + '-01' : first;
    if (start < floor && floor <= end) start = floor;
  }
  function changeAnalyticsPeriod() {
    if (analyticsPeriod === 'custom') { showFilters = true; return; }
    refresh();
  }
  function changeAnalyticsInterval(interval: Interval) {
    if (granularity === interval) return;
    granularity = interval;
    if (analyticsPeriod.startsWith('range-')) analyticsPeriod = 'recent';
    refresh();
  }
  function changeDateFilter() {
    if (page === 'analytics') analyticsPeriod = 'custom';
    if (start && end) refresh();
  }
  function inspectMonth(value: string) {
    if (loading) return;
    const range = monthRange(value);
    inspectPeriod(range.start > start ? range.start : start, range.end < end ? range.end : end);
  }
  function inspectWeek(monday: string) {
    if (loading) return;
    const week = summary?.weekly.find((row: Row) => row.date === monday);
    if (week) inspectPeriod(week.start, week.end);
  }
  function inspectPeriod(from: string, to: string) {
    analyticsPeriod = 'custom';
    start = from;
    end = to;
    granularity = 'daily';
    refresh();
  }
  function changeFoodTab(id: string) {
    if (foodTab === id) return;
    foodTab = id;
    refresh();
  }
  function changeMonth(value: string) {
    if (!value) return;
    if (page === 'personal') personalMonth = value;
    else {
      month = value;
      ({start, end} = monthRange(month));
      selectedDay = '';
    }
    refresh();
  }
  function shiftMonth(delta:number){const d=new Date(selectedMonth+'-01T12:00:00');d.setMonth(d.getMonth()+delta);changeMonth(`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`);}
  function theme(){dark=!dark;document.documentElement.dataset.theme=dark?'dark':'light';localStorage.setItem('together-theme',dark?'dark':'light');}
  async function archive(resource:string,row:Row){try{await api(`/${resource}/${row.id}/archive?archived=${!row.archived}`,'PATCH');await refreshAfterWrite();notify(row.archived?'Restored.':'Archived. You can restore this later.');}catch(e){error=(e as Error).message;}}
  function remove(resource:string,row:Row){confirmation={title:'Permanently delete this record?',message:'This cannot be undone. Related totals and balances will be recalculated. Archiving is available if you want to keep the record.',run:async()=>{await api(`/${resource}/${row.id}?confirm=true`,'DELETE');await refreshAfterWrite();notify('Record deleted.');}};}
  async function confirmAction(){if(!confirmation)return;busy=true;try{await confirmation.run();confirmation=null;}catch(e){error=(e as Error).message;confirmation=null;}finally{busy=false;}}
  function selectDay(day: string) {
    if (page !== 'spending') {
      calendarView = true;
      navigate('spending');
    }
    selectedDay = selectedDay === day ? '' : day;
  }
  function requestRestore(){if(!restoreFile)return;confirmation={title:'Replace all household data?',message:`Restore “${restoreFile.name}”? This replaces current spending, meals, and settings. Download a backup first. Invalid backups will be rejected without changing your data.`,run:async()=>{const body=new FormData();body.append('file',restoreFile!);const result=await fetch('/api/restore?confirm=true',{method:'POST',body});if(!result.ok){const data=await result.json();throw new Error(data.detail);}restoreFile=null;await refreshAfterWrite();notify('Backup restored successfully.');}};}
  onMount(()=>{
    dark=localStorage.getItem('together-theme')==='dark';document.documentElement.dataset.theme=dark?'dark':'light';
    const hash=location.hash.slice(1);if([...nav.map(n=>n.id),'settings'].includes(hash))setPage(hash);refresh();
    const hashChange=()=>{const next=location.hash.slice(1) || 'dashboard';if(next!==page && [...nav.map(n=>n.id),'settings'].includes(next)){setPage(next);refresh();}};
    const off=()=>offline=true,on=()=>{offline=false;dataRequests.clear();refresh();};
    window.addEventListener('hashchange',hashChange);window.addEventListener('offline',off);window.addEventListener('online',on);
    return()=>{clearTimeout(toastTimer);window.removeEventListener('hashchange',hashChange);window.removeEventListener('offline',off);window.removeEventListener('online',on);};
  });
</script>

<svelte:head><title>{sectionName} · Finances</title></svelte:head>

{#snippet rowActions(resource:string,row:Row)}
  <div class="row-actions"><button class="icon-button" aria-label="Edit record" onclick={()=>open(resource,row)}><Icon name="edit" size={16}/></button><button class="icon-button" aria-label={row.archived?'Restore record':'Archive record'} onclick={()=>archive(resource,row)}><Icon name={row.archived?'repeat':'archive'} size={16}/></button><button class="icon-button danger" aria-label="Delete record" onclick={()=>remove(resource,row)}><Icon name="trash" size={16}/></button></div>
{/snippet}
{#snippet filtersPanel()}
  <div class="filters-panel">
    <label>From<input type="date" bind:value={start} onchange={changeDateFilter}/></label><label>To<input type="date" bind:value={end} onchange={changeDateFilter}/></label>
    <label>Category<select bind:value={category} onchange={()=>refresh()}><option value="">All categories</option>{#each categories as c}<option value={String(c.id)}>{categoryPath(c.id,categories)}</option>{/each}</select></label>
    <label>Merchant<select bind:value={merchant} onchange={()=>refresh()}><option value="">All merchants</option>{#each merchants as m}<option value={String(m.id)}>{m.name}</option>{/each}</select></label>
    <label>Paid by<select bind:value={payer} onchange={()=>refresh()}><option value="">Either person</option><option value="1">Ajla</option><option value="2">Faris</option></select></label>
    <label>Allocated to<select bind:value={person} onchange={()=>refresh()}><option value="">Either person</option><option value="1">Ajla</option><option value="2">Faris</option></select></label>
    <label>Day type<select bind:value={dayType} onchange={()=>refresh()}><option value="">Every day</option><option value="weekday">Weekday</option><option value="weekend">Weekend</option></select></label>
    <label>Allocation<select bind:value={allocation} onchange={()=>refresh()}><option value="">Any allocation</option><option value="shared">Shared</option><option value="personal">Personal</option></select></label>
    {#if page==='analytics'}<label>Meal type<select bind:value={mealType} onchange={()=>refresh()}><option value="">All meals</option>{#each ['Breakfast','Lunch','Dinner','Snack','Other'] as t}<option>{t}</option>{/each}</select></label>{/if}
    <button class="text-button" onclick={()=>clearFilters()}><Icon name="close" size={14}/>Clear filters</button>
  </div>
{/snippet}

<div class="app-shell">
  <aside class:mobile-open={mobileNav} class="sidebar">
    <a class="brand" href="#dashboard" onclick={(e)=>{e.preventDefault();navigate('dashboard');}}><span class="brand-mark"><Icon name="home" size={23} stroke={1.6}/></span>Finances<span class="brand-period">.</span></a>
    <button class="household-switch" onclick={()=>navigate('settings')}><span class="household-symbol">A<span>F</span></span><span><strong>Ajla & Faris</strong><small>Our household</small></span><Icon name="down" size={15}/></button>
    <div class="nav-caption">YOUR SPACE</div><nav aria-label="Main navigation">{#each nav as n}<a href={'#'+n.id} class:active={page===n.id} onclick={(e)=>{e.preventDefault();navigate(n.id);}}><Icon name={n.icon} size={19}/>{n.label}{#if n.id==='settlements' && settlements.balance.amount_cents>0}<span class="nav-dot"></span>{/if}</a>{/each}</nav>
    <div class="sidebar-bottom"><a class:active={page==='settings'} class="settings-link" href="#settings" onclick={(e)=>{e.preventDefault();navigate('settings');}}><Icon name="settings" size={19}/>Settings</a><div class="sidebar-profile"><div class="paired-avatars"><span class="avatar ajla">A</span><span class="avatar faris">F</span></div><span><strong>Made for two</strong><small>One shared picture</small></span><button class="icon-button" aria-label={dark?'Switch to light mode':'Switch to dark mode'} onclick={theme}><Icon name={dark?'sun':'moon'} size={17}/></button></div></div>
  </aside>
  <div class="main-shell">
    <header class="topbar"><div class="breadcrumb"><button class="icon-button mobile-menu" aria-label="Toggle navigation" onclick={()=>mobileNav=!mobileNav}><Icon name="more"/></button><span>Our household</span><Icon name="chevron" size={13}/><strong>{sectionName}</strong></div><div class="topbar-right"><span class="sync-status" class:is-offline={offline || !!error}><i></i>{offline?'Offline':error?'Connection issue':loading?'Updating…':'All up to date'}</span><span class="topbar-divider"></span><span class="today-label">{new Date().toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short'})}</span><span class="avatar ajla small">A</span></div></header>
    <div class="content-scroll" bind:this={contentScroll}>
    <main>
      <div class="page-heading">
        <div>
          {#if page!=='dashboard' && page!=='personal'}<div class="eyebrow">{page==='food'?'FROM YOUR KITCHEN':page==='settlements'?'FAIR & SQUARE':page==='settings'?'THE ESSENTIALS':'YOUR HOUSEHOLD'}</div>{/if}
          <h1>{titles[page]}</h1>
          {#if subtitles[page]}<p>{subtitles[page]}</p>{/if}
        </div>
        <div class="heading-actions">
          {#if !['analytics','settings','settlements'].includes(page) && !(page==='food' && foodTab!=='meals')}
            <div class="month-picker">
              <button class="icon-button previous" aria-label="Previous month" onclick={()=>shiftMonth(-1)}><Icon name="chevron" size={14}/></button>
              <label><Icon name="calendar" size={16}/><span>{formatMonth(selectedMonth)}</span><input aria-label="Select month" type="month" value={selectedMonth} onchange={(e)=>{if(e.currentTarget.value)changeMonth(e.currentTarget.value);else e.currentTarget.value=selectedMonth;}}/></label>
              <button class="icon-button" aria-label="Next month" onclick={()=>shiftMonth(1)}><Icon name="chevron" size={14}/></button>
            </div>
          {/if}
          {#if page!=='personal'}<button class="button" class:primary={page !== 'food' || foodTab !== 'meals'} onclick={()=>open('transactions')} disabled={offline || !bootstrapReady}><Icon name="plus" size={17}/>Add spending</button>{/if}
        </div>
      </div>
      {#if error}<div class="error-banner" role="alert"><Icon name="info"/><span>{error} {summary?'Previously loaded values may be out of date.':'Start the backend and retry.'}</span><button class="button small" onclick={()=>refresh()}>Retry</button></div>{/if}
      {#if offline}<div class="error-banner"><Icon name="info"/><span>You're offline. Reconnect to load or save household data.</span></div>{/if}
      {#if demoData}<div class="demo-note"><span class="small-dot"></span>Fictional demo household · Explore freely. Use a fresh database for your real spending.</div>{/if}
      {#if loading && loadedPage!==page && page!=='personal' && page!=='food'}<p class="section-loading muted" role="status">Loading {sectionName.toLowerCase()}…</p>{/if}
      {#if page==='personal'}
        <PersonalTotals people={personalData.people} month={personalMonth} ready={loadedPage===page && personalData.month===personalMonth}
          {loading} {offline} {changeMonth} refresh={refreshPersonalAfterWrite} {notify}/>
      {:else if page==='food'}
        <div class="section-toolbar"><div class="tabs">{#each [{id:'patterns',name:'Purchase patterns'},{id:'meals',name:'Meals'},{id:'prices',name:'Price history'}] as t}<button class:active={foodTab===t.id} onclick={()=>changeFoodTab(t.id)}>{t.name}</button>{/each}</div>{#if foodTab==='meals'}<button class="button primary" onclick={()=>open('meals')}><Icon name="plus" size={16}/>Log a meal</button>{/if}</div>
        {#if foodTab==='patterns'}
          <PurchasePatterns rows={readyFoodTab === 'patterns' ? purchasePatterns : []} period={patternPeriod}
            loading={loading && readyFoodTab !== 'patterns'} unavailable={readyFoodTab !== 'patterns' && !loading}
            onPeriodChange={(period) => { patternPeriod = period; refresh(); }}/>
        {:else if readyFoodTab !== foodTab}
          {#if loading}<p class="card empty-state" role="status">{foodTab === 'prices' ? 'Loading price history…' : 'Loading meals…'}</p>{/if}
        {:else if foodTab==='prices'}<section class="card"><div class="card-heading"><div><h2>The price of everyday things</h2><p>Derived from itemized purchases. Quantities normalize to kg, litres, or pieces.</p></div></div><div class="table-scroll"><table><thead><tr><th>Product</th><th>Date</th><th>Merchant</th><th>Quantity</th><th>Price</th><th>Comparable price</th></tr></thead><tbody>{#each visiblePrices as p}<tr><td><strong>{p.name}</strong></td><td>{dateLabel(p.date)}</td><td>{p.merchant}</td><td>{Number(p.quantity)} {p.unit}</td><td>{money(p.total_cents)}</td><td class="numeric">{money(p.price_per_unit_cents)} / {p.price_unit}</td></tr>{/each}</tbody></table>{#if !prices.length}<div class="empty-state"><h3>Your price history starts with items</h3><p>Add optional item details to a purchase to compare prices.</p></div>{/if}</div>
          {#if prices.length}<div class="price-pagination">
            <span class="muted" aria-live="polite">{priceOffset + 1}–{Math.min(priceOffset + pricePageSize, prices.length)} of {prices.length} entries</span>
            <label>Rows per page<select aria-label="Price history rows per page" bind:value={pricePageSize} onchange={() => pricePage = 1}>{#each [10,25,50] as size}<option value={size}>{size}</option>{/each}</select></label>
            <div class="price-page-controls" role="group" aria-label="Price history pagination">
              <button class="button small" aria-label="Previous price history page" disabled={currentPricePage === 1} onclick={() => pricePage = currentPricePage - 1}><span class="previous-price-icon"><Icon name="chevron" size={14}/></span>Previous</button>
              <span>Page {currentPricePage} of {pricePageCount}</span>
              <button class="button small" aria-label="Next price history page" disabled={currentPricePage === pricePageCount} onclick={() => pricePage = currentPricePage + 1}>Next<Icon name="chevron" size={14}/></button>
            </div>
          </div>{/if}</section>
        {:else}
          {#snippet mealActions(meal: Row)}
            {@render rowActions('meals', meal)}
          {/snippet}
          <MealLog rows={mealRows} range={selectedRangeLabel} bind:archived={showArchived} actions={mealActions}/>
        {/if}
      {:else if loadedPage===page}
      {#if page==='dashboard' && summary}
        <div class="stat-grid">
          <section class="stat-card"><div class="stat-label">Total spending<Icon name="wallet" size={17}/></div><div class="stat-value">{money(summary.total_cents)}</div><div class="stat-footer">{#if summary.change_percent!==null}<span class:positive={summary.change_percent<=0} class="change-pill"><Icon name={summary.change_percent<=0?'arrowDown':'trend'} size={12}/>{Math.abs(summary.change_percent)}%</span><span>vs previous period</span>{:else}<span>Actual recorded purchases</span>{/if}</div></section>
          <section class="stat-card"><div class="stat-label">Daily average<Icon name="calendar" size={17}/></div><div class="stat-value">{money(summary.daily_average_cents)}</div><div class="stat-footer">{summary.count > summary.typical_count ? `${money(summary.excluded_total_cents)} excluded from averages` : 'Average spent per day'}</div></section>
          <section class="stat-card"><div class="stat-label">Projected month<Icon name="trend" size={17}/></div><div class="stat-value">{money(summary.projected_cents)}</div><div class="stat-footer">Full month at this daily rate</div></section>
          <section class="stat-card balance-stat"><div class="stat-label">Between the two of you<Icon name="settlements" size={18}/></div><div class="stat-value">{money(settlements.balance.amount_cents)}</div><div class="stat-footer"><span>{settlements.balance.amount_cents?`${settlements.balance.from_user_id===1?'Ajla':'Faris'} owes ${settlements.balance.to_user_id===1?'Ajla':'Faris'}`:'All square. Nice and simple.'}</span><button class="text-button" onclick={()=>open('settlements')}>Settle up<Icon name="arrow" size={14}/></button></div></section>
        </div>
        <div class="dashboard-charts"><section class="card spending-chart-card"><div class="card-heading"><div><h2>Spending over time</h2></div><span class="chart-legend"><i></i>Daily spending</span></div><TrendChart data={summary.daily} onclick={selectDay}/><div class="chart-note"><span><span class="dashed-key"></span>7-day rolling average</span><span>Click a day to explore<Icon name="arrow" size={13}/></span></div></section><section class="card category-card"><div class="card-heading"><h2>Where it goes</h2><button class="icon-button" aria-label="Explore category analytics" onclick={()=>navigate('analytics')}><Icon name="arrow" size={17}/></button></div><div class="category-layout"><div class="doughnut" style={`background:${doughnut}`}><div><span>{summary.categories.length}</span><small>categories</small></div></div><div class="category-legend">{#each summary.categories.slice(0,5) as c}<button onclick={()=>navigate('analytics', String(c.id))}><CategoryMark category={categories.find(category => category.id === c.id)} size={24}/><span>{c.name}</span><b>{money(c.total_cents)}</b></button>{/each}{#if !summary.categories.length}<p class="muted">Your categories will appear as you add spending.</p>{/if}</div></div><div class="category-bottom">Every purchase has its place.<Icon name="leaf" size={16}/></div></section></div>
        <div class="dashboard-bottom"><section class="card recent-card"><div class="card-heading"><div><h2>Recent spending</h2><p>A few of the latest little things.</p></div><button class="text-button" onclick={()=>navigate('spending')}>View all<Icon name="arrow" size={15}/></button></div><TransactionTable {categories} rows={transactions.slice(0,5)} edit={(t)=>open('transactions',t)} compact/></section><div class="right-stack"><section class="card food-snapshot"><div class="card-heading"><h2>At your table</h2><span class="subtle-icon"><Icon name="food" size={20}/></span></div><div class="food-amount">{money(summary.food.spending_cents)}<span>food spending</span></div><div class="food-split-bar"><i style={`width:${summary.food.groceries_cents/Math.max(summary.food.spending_cents,1)*100}%`}></i></div><div class="food-mini-row"><span><i class="legend-dot green"></i>Groceries</span><strong>{money(summary.food.groceries_cents)}</strong></div><div class="food-mini-row"><span><i class="legend-dot sand"></i>Eating out & coffee</span><strong>{money(summary.food.eating_out_cents+summary.food.coffee_cents)}</strong></div><button class="food-link text-button" onclick={()=>navigate('food')}>Step into the kitchen<Icon name="arrow" size={15}/></button></section><section class="insight-card"><span class="insight-icon"><Icon name="sun" size={21}/></span><div><span class="eyebrow">A LITTLE INSIGHT</span><p>{#if summary.merchants.length}<strong>{summary.merchants[0].name}</strong> is your biggest stop this period, with {money(summary.merchants[0].total_cents)} spent.{:else}Your spending patterns will take shape as you go.{/if}</p></div></section></div></div>
      {:else if page==='spending' && summary}
        <section class="card"><div class="list-toolbar"><form class="search-field" onsubmit={(e)=>{e.preventDefault();refresh();}}><Icon name="search" size={17}/><input aria-label="Search spending" placeholder="Search merchants or items…" bind:value={search}/></form><div class="toolbar-actions"><button class:active={showFilters} class="button" onclick={()=>showFilters=!showFilters}><Icon name="filter" size={16}/>Filters{#if activeFilters}<span class="count-badge">{activeFilters}</span>{/if}</button><div class="segmented"><button class:active={!calendarView} onclick={()=>calendarView=false}>List</button><button class:active={calendarView} onclick={()=>calendarView=true}><Icon name="calendar" size={14}/>Calendar</button></div><a class="button icon-only" aria-label="Export filtered CSV" href={'/api/export/csv?'+query()+'&archived='+showArchived}><Icon name="download" size={17}/></a></div></div>
        {#if showFilters}{@render filtersPanel()}{/if}
        <div class="list-summary"><span><strong>{money(transactions.reduce((a,t)=>a+(t.matching_total_cents ?? t.total_cents),0))}</strong> across {transactions.length} purchases <span class="muted">· {selectedRangeLabel}</span></span><label class="checkbox-label"><input type="checkbox" bind:checked={showArchived} onchange={()=>refresh()}/>Archived</label></div>
        {#if calendarView}<div class="calendar-grid"><div class="calendar-weekdays">{#each ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'] as d}<span>{d}</span>{/each}</div><div class="calendar-days">{#each Array((new Date(start+'T12:00:00').getDay()+6)%7) as _}<div class="calendar-blank"></div>{/each}{#each summary.daily as day}<button class:chosen={selectedDay===day.date} class:is-today={day.date===today()} style={`--intensity:${Math.min(.75,day.total_cents/Math.max(...summary.daily.map((d:Row)=>d.total_cents),1)*.7+.03)}`} onclick={()=>selectDay(day.date)}><span>{Number(day.date.slice(-2))}</span><strong>{day.total_cents?money(day.total_cents):'—'}</strong></button>{/each}</div></div>{/if}
        {#if selectedDay}<div class="selected-day"><strong>{dateLabel(selectedDay,true)}</strong><button class="text-button" onclick={()=>selectedDay=''}>Show all days<Icon name="close" size={14}/></button></div>{/if}
        <TransactionTable {categories} rows={pagedTransactions} edit={(t)=>open('transactions',t)} archive={(t)=>archive('transactions',t)} remove={(t)=>remove('transactions',t)}/>
        {#if visibleTransactions.length}<div class="price-pagination">
          <span class="muted" aria-live="polite">{spendingOffset + 1}–{Math.min(spendingOffset + spendingPageSize, visibleTransactions.length)} of {visibleTransactions.length} purchases</span>
          <div class="price-page-controls" role="group" aria-label="Spending pagination">
            <button class="button small" aria-label="Previous spending page" disabled={currentSpendingPage === 1} onclick={()=>spendingPage = currentSpendingPage - 1}><span class="previous-price-icon"><Icon name="chevron" size={14}/></span>Previous</button>
            <span>Page {currentSpendingPage} of {spendingPageCount}</span>
            <button class="button small" aria-label="Next spending page" disabled={currentSpendingPage === spendingPageCount} onclick={()=>spendingPage = currentSpendingPage + 1}>Next<Icon name="chevron" size={14}/></button>
          </div>
        </div>{/if}</section>
      {:else if page==='analytics' && summary}
        <div class="section-toolbar"><div class="range-label"><Icon name="calendar" size={18}/>{loadedAnalyticsRange}<span class="muted">· {summary.count} purchases</span></div><button class:active={showFilters} class="button" onclick={()=>showFilters=!showFilters}><Icon name="filter" size={16}/>Explore filters{#if activeFilters}<span class="count-badge">{activeFilters}</span>{/if}</button></div>
        {#if showFilters}<section class="card below-filters">{@render filtersPanel()}</section>{/if}
        <section class="card" aria-busy={loading}>
          <div class="card-heading analytics-chart-heading">
            <div>
              <h2>{loadedGranularity === 'monthly' ? 'Monthly spending' : loadedGranularity === 'weekly' ? 'Weekly spending' : 'Daily spending'}</h2>
              <p>{loadedGranularity === 'monthly' ? 'Hover for the amounts. Select a month to see its daily spending.' : loadedGranularity === 'weekly' ? 'Weeks run Monday to Sunday. Select a week to see its daily spending.' : 'The dashed line shows the 7-day rolling average.'}</p>
            </div>
            <div class="analytics-chart-controls">
              <div class="segmented" role="group" aria-label="Chart interval">
                {#each intervals as interval}
                  <button class:active={granularity===interval} aria-pressed={granularity===interval} onclick={()=>changeAnalyticsInterval(interval)}>
                    {interval[0].toUpperCase()+interval.slice(1)}
                  </button>
                {/each}
              </div>
              <select class="analytics-period" aria-label="Analytics period" bind:value={analyticsPeriod} onchange={changeAnalyticsPeriod}>
                {#each rangeSettings.choices as count}
                  <option value={count === rangeSettings.initial ? 'recent' : 'range-' + count}>Last {count} {rangeSettings.unit}</option>
                {/each}
                {#each analyticsYears as year}<option value={String(year)}>{year}</option>{/each}
                <option value="custom">Custom dates</option>
              </select>
              {#if granularity !== 'daily'}
                <div class="segmented" role="group" aria-label="Bar display">
                  <button class:active={stackedSpending} aria-pressed={stackedSpending} onclick={() => stackedSpending = true}>By person</button>
                  <button class:active={!stackedSpending} aria-pressed={!stackedSpending} onclick={() => stackedSpending = false}>Total</button>
                </div>
              {/if}
            </div>
          </div>
            <TrendChart data={summary[loadedGranularity]} people={loadedGranularity === 'daily' ? [] : summary.people} stacked={stackedSpending}
              onclick={loadedGranularity === 'monthly' ? inspectMonth : loadedGranularity === 'weekly' ? inspectWeek : undefined}/>
            {#if (loadedGranularity === 'monthly' && summary.monthly.length > 1) || summary.count > summary.typical_count}
              <div class="analytics-chart-summary muted">
                {#if loadedGranularity === 'monthly' && summary.monthly.length > 1}
                  <span><strong>{money(summary.monthly_average_cents)}</strong> per month on average across {summary.monthly.length} months</span>
                {/if}
                {#if summary.count > summary.typical_count}
                  <span>{money(summary.excluded_total_cents)} excluded from averages</span>
                {/if}
              </div>
            {/if}
        </section>
        <SpendingShares people={summary.people} periods={loadedGranularity === 'weekly' ? summary.weekly : summary.monthly}
          weekly={loadedGranularity === 'weekly'} inspect={loadedGranularity === 'weekly' ? inspectWeek : loadedGranularity === 'monthly' ? inspectMonth : undefined}/>
        <div class="stat-grid below"><section class="stat-card"><div class="stat-label">Total spending</div><div class="stat-value">{money(summary.total_cents)}</div><p class="helper">{summary.count} recorded transactions</p></section><section class="stat-card"><div class="stat-label">Typical average purchase</div><div class="stat-value">{money(summary.mean_cents)}</div><p class="helper">Typical median: {money(summary.median_cents)}</p></section><section class="stat-card"><div class="stat-label">Largest purchase</div><div class="stat-value">{money(summary.max_cents)}</div><p class="helper">Smallest: {money(summary.min_cents)}</p></section><section class="stat-card"><div class="stat-label">Purchase variation</div><div class="stat-value">{money(summary.stddev_cents)}</div><p class="helper">How much purchase amounts vary</p></section></div>
        <div class="two-column below"><section class="card"><div class="card-heading"><h2>By category</h2></div><div class="ranked-list">{#each summary.categories as c}<div class="ranked-row"><div><CategoryMark category={categories.find(category => category.id === c.id)} size={24}/><strong>{c.name}</strong><b>{money(c.total_cents)}</b></div><div class="rank-track"><i style={`width:${c.total_cents/Math.max(summary.total_cents,1)*100}%;background:${c.color}`}></i></div></div>{/each}</div><details class="analysis-details"><summary>Explore subcategories</summary>{#each summary.subcategories as c}<div class="food-mini-row"><span>{c.name}</span><b>{money(c.total_cents)}</b></div>{/each}</details><details class="analysis-details"><summary>Actual category totals by month</summary>{#each summary.category_trends as t}<h4>{t.month}</h4>{#each Object.entries(t.categories) as [name,total]}<div class="food-mini-row"><span>{name}</span><b>{money(Number(total))}</b></div>{/each}{/each}</details></section><section class="card"><div class="card-heading"><h2>Your most-visited stops</h2></div><div class="merchant-analysis">{#each summary.merchants as m,i}<details><summary><span class="rank-number">{String(i+1).padStart(2,'0')}</span><span class="grow"><strong>{m.name}</strong><small>{m.count} visits · {money(m.average_cents)} typical average ({m.typical_count} visits)</small></span><b>{money(m.total_cents)}</b></summary><div class="merchant-category-breakdown">{#each m.categories as c}<p>{c.name}: {money(c.total_cents)} · {Math.round(c.total_cents/Math.max(c.category_total_cents,1)*100)}% of category spending</p>{/each}</div></details>{/each}</div></section></div>
        <div class="below"><section class="card"><div class="card-heading"><div><h2>The shape of your week</h2><p>{mostExpensiveDay.average_cents?mostExpensiveDay.weekday+' has the highest typical daily average.':'Add spending to see your weekday patterns.'}</p></div></div><div class="weekday-chart">{#each summary.weekdays as d}<div><span>{money(d.average_cents)}</span><i style={`height:${Math.max(3,d.average_cents/Math.max(...summary.weekdays.map((d:Row)=>d.average_cents),1)*105)}px`}></i><small>{d.weekday.slice(0,3)}</small></div>{/each}</div><div class="weekday-footer"><span>Weekday average <b>{money(summary.weekday_average_cents)}</b></span><span>Weekend average <b>{money(summary.weekend_average_cents)}</b></span></div></section></div>
        <section class="card below"><div class="card-heading"><div><h2>Food, in perspective</h2><p>Spending follows transaction filters. Consumption follows dates, meal type, and person.</p></div><Icon name="food"/></div><div class="food-analysis-grid">{#each [{label:'Groceries',value:summary.food.groceries_cents},{label:'Eating out',value:summary.food.eating_out_cents},{label:'Coffee & snacks',value:summary.food.coffee_cents},{label:'Typical food spending / day',value:summary.food.daily_cents},{label:'Meal consumption',value:summary.food.consumption_cents},{label:'Average meal',value:summary.food.average_meal_cents}] as metric}<div><span>{metric.label}</span><strong>{money(metric.value)}</strong></div>{/each}</div></section>
      {:else if page==='settlements'}
        <section class="settlement-hero card"><div class="settlement-art"><span class="avatar ajla">A</span><Icon name="settlements" size={28}/><span class="avatar faris">F</span></div><span class="eyebrow">YOUR CURRENT BALANCE · ALL TIME</span><h2>{settlements.balance.amount_cents?`${settlements.balance.from_user_id===1?'Ajla':'Faris'} owes ${settlements.balance.to_user_id===1?'Ajla':'Faris'}`:'You’re all square.'}</h2><div class="settlement-total">{money(settlements.balance.amount_cents)}</div><p>Shared expenses, personal allocations, and past settlements.<br/>All brought together in one simple number.</p><button class="button primary" onclick={()=>open('settlements')}><Icon name="check" size={17}/>Record a settlement</button></section>
        <section class="card below"><div class="card-heading"><div><h2>Settlement history</h2><p>The times you made things even.</p></div><label class="checkbox-label"><input type="checkbox" bind:checked={showArchived}/>Archived</label></div><div class="table-scroll"><table><thead><tr><th>Date</th><th>Payment</th><th>Amount</th><th></th></tr></thead><tbody>{#each settlements.history.filter((s:Row)=>!!s.archived===showArchived).toReversed() as s}<tr><td>{dateLabel(s.date,true)}</td><td><strong>{s.from_user_id===1?'Ajla':'Faris'}</strong> paid {s.to_user_id===1?'Ajla':'Faris'}</td><td class="numeric">{money(s.amount_cents)}</td><td>{@render rowActions('settlements',s)}</td></tr>{/each}</tbody></table>{#if !settlements.history.length}<div class="empty-state"><Icon name="settlements" size={28}/><h3>A fresh page</h3><p>When you settle up, your payment history will appear here.</p></div>{/if}</div></section>
      {:else if page==='settings'}
        <div class="section-toolbar"><div class="tabs">{#each [{id:'general',name:'Household'},{id:'categories',name:'Categories'},{id:'merchants',name:'Merchants'},{id:'data',name:'Export & backup'}] as t}<button class:active={settingsTab===t.id} onclick={()=>settingsTab=t.id}>{t.name}</button>{/each}</div></div>
        {#if settingsTab==='general'}<section class="card settings-card"><div class="card-heading"><h2>A home for Ajla & Faris</h2><Icon name="home"/></div><div class="setting-row"><span class="avatar ajla">A</span><div class="grow"><strong>Ajla</strong><p>Household member</p></div><span class="status-badge">Shared access</span></div><div class="setting-row"><span class="avatar faris">F</span><div class="grow"><strong>Faris</strong><p>Household member</p></div><span class="status-badge">Shared access</span></div><div class="setting-row"><div class="grow"><strong>Appearance</strong><p>A comfortable view, day or night.</p></div><button class="button" onclick={theme}><Icon name={dark?'sun':'moon'} size={16}/>{dark?'Light mode':'Dark mode'}</button></div><div class="setting-row"><div class="grow"><strong>Currency</strong><p>All household amounts use euros.</p></div><b>EUR €</b></div><div class="setting-row"><Icon name="shield" size={22}/><div class="grow"><strong>Local & shared</strong><p>This version uses your local backend without a login. Both people work with the same household data.</p></div></div></section>
        {:else if settingsTab==='categories' || settingsTab==='merchants'}<section class="card"><div class="card-heading"><div><h2>{settingsTab==='categories'?'Give every purchase a place':'Your everyday stops'}</h2><p>{settingsTab==='categories'?'Create, rename, move, or deactivate categories.':'Edit merchant details and set category suggestions, or let history guide you.'}</p></div><button class="button" onclick={()=>open(settingsTab)}><Icon name="plus" size={16}/>Add {settingsTab==='categories'?'category':'merchant'}</button></div><div class="table-scroll"><table><thead><tr><th>Name</th><th>{settingsTab==='categories'?'Parent':'Category suggestion'}</th><th>Status</th><th></th></tr></thead><tbody>{#each settingsTab==='categories'?categories:merchants as r}<tr><td>{#if settingsTab==='categories'}<span class="category-name"><CategoryMark category={r}/><strong>{r.name}</strong></span>{:else}<strong>{r.name}</strong>{/if}</td><td class="muted">{settingsTab==='categories'?(r.parent_id?categoryPath(r.parent_id,categories):'Top-level'):r.suggested_category_id?categoryPath(r.suggested_category_id,categories):'No history yet'}</td><td><span class="record-status" class:is-active={r.active}><span class="record-status-dot" aria-hidden="true"></span>{r.active?'Active':'Inactive'}</span></td><td><div class="row-actions"><button class="icon-button" aria-label={`Edit ${r.name}`} onclick={()=>open(settingsTab,r)}><Icon name="edit" size={16}/></button><button class="icon-button danger" aria-label={`Delete ${r.name}`} onclick={()=>remove(settingsTab,r)}><Icon name="trash" size={16}/></button></div></td></tr>{/each}</tbody></table></div></section>
        {:else}<section class="card settings-card"><div class="card-heading"><div><h2>Your data belongs to you</h2><p>Download a copy whenever you need it. Backups include all household records.</p></div><Icon name="download"/></div>{#each [{type:'csv',name:'Spending spreadsheet',text:'Transactions, splits, and item details. Opens in your spreadsheet app.'},{type:'json',name:'Complete application export',text:'All records, relationships, and settings in a portable JSON file.'},{type:'sqlite',name:'SQLite database backup',text:'A consistent snapshot of the entire database, ready to restore.'}] as option}<div class="setting-row"><span class="file-icon">{option.type.toUpperCase()}</span><div class="grow"><strong>{option.name}</strong><p>{option.text}</p></div><a class="button" href={'/api/export/'+option.type}><Icon name="download" size={16}/>Download</a></div>{/each}<div class="restore-area"><h3>Restore a backup</h3><p>Choose a Finances JSON export or SQLite backup. You’ll confirm before any current data is replaced.</p><div class="restore-controls">
  <label class="backup-picker" class:has-file={!!restoreFile}>
    <span class="backup-picker-icon"><Icon name={restoreFile ? 'check' : 'upload'} size={23}/></span>
    <span class="backup-picker-copy"><strong>{restoreFile ? restoreFile.name : 'Choose a backup file'}</strong><span>{restoreFile ? `${(restoreFile.size / 1024).toLocaleString('en-GB', {maximumFractionDigits: 1})} KB ? Ready to restore` : 'JSON or SQLite backup (.json, .sqlite, .db)'}</span></span>
    <span class="backup-picker-action">{restoreFile ? 'Change file' : 'Browse files'}</span>
    <input aria-label="Choose backup file" type="file" accept=".json,.sqlite,.db" onchange={(e)=>{const file=e.currentTarget.files?.[0];if(file)restoreFile=file;e.currentTarget.value='';}}/>
  </label>
  {#if restoreFile}<button class="icon-button" aria-label="Remove selected backup" title="Remove selected backup" onclick={()=>restoreFile=null}><Icon name="close" size={18}/></button>{/if}
  <button class="button" class:primary={!!restoreFile} disabled={!restoreFile} onclick={requestRestore}>Restore backup</button>
</div></div></section>{/if}
      {/if}
      {/if}
    </main>
    </div>
  </div>
</div>
{#if modal}<Modal title={modal==='transactions'?(editing?'Edit spending':'Add spending'):modal==='meals'?(editing?.id?'Edit meal':'What’s on the table?'):modal==='settlements'?(editing?'Edit settlement':'Settle up, simply'):modal==='categories'?(editing?'Edit category':'Create a category'):(editing?'Edit merchant':'Add a merchant')} subtitle={modal==='transactions'?'The essentials are enough. Add the details if you like.':modal==='meals'?'A consumption estimate, separate from your spending.':''} close={close} roomy={modal==='transactions'} wide={['transactions','meals'].includes(modal)}>
  {#if modal==='transactions'}
    <SpendingForm {nextOddCentUserId} initial={editing} {categories} {merchants} {saved} cancel={close}/>
  {:else if modal==='meals'}
    {#await mealOptions}
      <div class="confirmation-content"><p role="status">Loading purchases for this meal…</p><div class="modal-actions"><button class="button" onclick={close}>Cancel</button></div></div>
    {:then options}
      {#if options}<FoodForm prices={options[0]} initial={editing} transactions={options[1]} {saved} cancel={close}/>{/if}
    {:catch problem}
      <div class="confirmation-content"><p role="alert">{problem.message}</p><div class="modal-actions"><button class="button" onclick={close}>Cancel</button><button class="button primary" onclick={loadMealOptions}>Retry</button></div></div>
    {/await}
  {:else}
    <SimpleForm kind={modal} initial={editing} {categories} balance={settlements.balance} {saved} cancel={close}/>
  {/if}
</Modal>{/if}
{#if confirmation}<Modal title={confirmation.title} close={()=>{if(!busy)confirmation=null;}}><div class="confirmation-content"><p>{confirmation.message}</p><div class="modal-actions"><button class="button" disabled={busy} onclick={()=>confirmation=null}>Cancel</button><button class="button destructive" disabled={busy} onclick={confirmAction}>{busy?'Working…':'Confirm'}</button></div></div></Modal>{/if}
{#if toast}<div class="toast" role="status"><span><Icon name="check" size={17}/></span>{toast}<button class="icon-button" aria-label="Dismiss notification" onclick={()=>toast=''}><Icon name="close" size={15}/></button></div>{/if}
