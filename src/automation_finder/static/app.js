'use strict';
// Plain JS, no build step. All user text goes into the page with textContent, never innerHTML.

const $ = (id) => document.getElementById(id);
const KIND_OPTIONS = [
  ['rule', 'Automatic (rule)'],
  ['ai', 'AI draft, person checks'],
  ['human', 'Person'],
  ['approval', 'Person signs off (yes/no)'],
];
let currentMap = null;
let currentPlan = null;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === 'string' ? data.detail
      : Array.isArray(data.detail) ? data.detail.map((d) => `${(d.loc || []).slice(-1)[0]}: ${d.msg}`).join('; ')
      : `HTTP ${res.status}`;
    throw new Error(detail);
  }
  return data;
}

function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  Object.assign(node, props);
  for (const c of children) node.append(c);
  return node;
}

function renderSteps(map) {
  const tbody = $('steps').querySelector('tbody');
  tbody.replaceChildren();
  map.steps.forEach((s, i) => {
    const select = el('select');
    select.setAttribute('aria-label', `Who does step ${i + 1}`);
    for (const [value, label] of KIND_OPTIONS) select.append(el('option', { value, textContent: label }));
    select.value = s.kind === 'human' && s.approval ? 'approval' : s.kind;
    const minutes = el('input', { type: 'number', min: '0', step: 'any', value: String(s.minutes || ''), placeholder: '0' });
    minutes.setAttribute('aria-label', `Minutes for step ${i + 1}`);
    const row = el('tr', {}, [
      el('td', { className: 'num', textContent: String(i + 1) }),
      el('td', {}, [el('span', { textContent: s.text }), el('span', { className: 'why', textContent: s.why })]),
      el('td', {}, [select]),
      el('td', {}, [minutes]),
    ]);
    row.dataset.kind = s.kind;
    select.addEventListener('change', () => { row.dataset.kind = select.value === 'approval' ? 'human' : select.value; });
    tbody.append(row);
  });
  $('map-source').textContent = map.source === 'rules'
    ? 'Mapped with fixed rules (no AI). Change anything that is wrong.'
    : `Mapped by ${map.source}. Change anything that is wrong.`;
  $('steps-card').hidden = false;
}

function mapFromTable() {
  const rows = [...$('steps').querySelectorAll('tbody tr')];
  const steps = currentMap.steps.map((s, i) => {
    const [select, minutes] = [rows[i].querySelector('select'), rows[i].querySelector('input')];
    const choice = select.value;
    const kind = choice === 'approval' ? 'human' : choice;
    return { ...s, kind, approval: choice === 'approval', minutes: Number(minutes.value) || 0,
      tool: kind === 'human' && choice !== 'approval' ? 'none' : s.tool };
  });
  return { ...currentMap, title: $('title').value.trim() || 'My process', steps };
}

function inputs() {
  const cost = $('cost').value.trim();
  return {
    runs_per_month: Number($('runs').value),
    ai_share: Number($('ai-share').value) / 100,
    hourly_cost: cost === '' ? null : Number(cost),
    currency: $('currency').value.trim() || 'USD',
  };
}

function renderPlan(plan) {
  const e = plan.estimate;
  $('hours').textContent = String(e.hours_saved_per_month);
  $('hours-of').textContent = `(of ${e.hours_now_per_month} h spent today)`;
  $('value').textContent = e.value_per_month === null ? 'Add the cost of an hour to see the value.'
    : `About ${e.value_per_month} ${e.currency} a month.`;
  $('worked').replaceChildren(...e.worked.map((w) => el('li', { textContent: w })));
  $('formula').textContent = `Formula: ${e.formula}.` + (e.missing_minutes.length
    ? ` Steps with no minutes count as 0: ${e.missing_minutes.join('; ')}.` : '');
  $('wf-errors').hidden = plan.workflow_errors.length === 0;
  $('wf-errors').textContent = plan.workflow_errors.length ? `Workflow check failed: ${plan.workflow_errors.join('; ')}` : '';
  $('proposal').textContent = plan.proposal;
  $('result-card').hidden = false;
}

async function doMap() {
  if (!$('description').value.trim()) {
    $('map-status').textContent = 'Describe the process first: one step per line works best.';
    return;
  }
  $('map-status').textContent = 'Mapping...';
  $('map').disabled = true;
  try {
    currentMap = await api('/api/map', { title: $('title').value, description: $('description').value });
    renderSteps(currentMap);
    $('result-card').hidden = true;
    $('map-status').textContent = '';
  } catch (err) {
    $('map-status').textContent = err.message;
  } finally {
    $('map').disabled = false;
  }
}

async function doPlan() {
  $('plan-status').textContent = 'Working...';
  $('plan').disabled = true;
  try {
    currentPlan = await api('/api/plan', { map: mapFromTable(), inputs: inputs() });
    renderPlan(currentPlan);
    $('plan-status').textContent = '';
    $('result-card').scrollIntoView({ behavior: 'smooth', block: 'start' });
  } catch (err) {
    $('plan-status').textContent = err.message;
  } finally {
    $('plan').disabled = false;
  }
}

function slug(text) {
  return (text.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'process').slice(0, 40);
}

function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = el('a', { href: url, download: name });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function copy(text, what) {
  try {
    await navigator.clipboard.writeText(text);
    $('copy-status').textContent = `${what} copied.`;
  } catch {
    $('copy-status').textContent = 'Copy is blocked here. Use the download button.';
  }
}

const workflowText = () => JSON.stringify(currentPlan.workflow, null, 2);

async function runExample(ex) {
  $('title').value = ex.title;
  $('description').value = ex.description;
  $('runs').value = String(ex.runs_per_month);
  $('cost').value = String(ex.hourly_cost);
  $('currency').value = ex.currency;
  await doMap();
  if (currentMap) await doPlan();
}

async function init() {
  $('map').addEventListener('click', doMap);
  $('plan').addEventListener('click', doPlan);
  $('dl-json').addEventListener('click', () => download(`${slug(currentPlan.workflow.name)}.workflow.json`, workflowText(), 'application/json'));
  $('copy-json').addEventListener('click', () => copy(workflowText(), 'Workflow JSON'));
  $('dl-md').addEventListener('click', () => download(`${slug(currentPlan.workflow.name)}.proposal.md`, currentPlan.proposal, 'text/markdown'));
  $('copy-md').addEventListener('click', () => copy(currentPlan.proposal, 'Proposal'));
  try {
    const examples = await api('/api/examples');
    for (const ex of examples) {
      const b = el('button', { textContent: ex.title, type: 'button' });
      b.addEventListener('click', () => runExample(ex));
      $('examples').append(b);
    }
  } catch (err) {
    $('examples').append(el('span', { className: 'status', textContent: `Examples unavailable: ${err.message}` }));
  }
}

init();
