// Berghain Challenge UI
// Minimal vanilla JS app (no build step needed)

const els = {};
const state = {
  gameId: null,
  constraints: [],
  stats: null,
  admitted: 0,
  rejected: 0,
  venueSize: 1000,
  person: null,
  attributeCounts: {},
  log: [],
  auto: false,
  autoTimer: null,
  attrProb: {}, // q_a conditional probabilities
  copulaAttrs: [], // attribute names
  copulaCorr: [], // correlation matrix
  copulaMarginals: [], // marginal probabilities
  copulaUpdateEvery: 100,
  copulaUpdateCount: 0,
  // NEW: Advanced optimization state
  rejectionBudget: 20000,
  constraintPriorities: {},
  observedFreqs: {},
  adaptiveProbabilities: {},
  totalObserved: 0,
  expectedDeficits: {}, // latest expected deficit projection per attribute
};

// Hardcoded API base via local lightweight proxy (see proxy.js)
const API_BASE = 'http://localhost:8080';

function qs(id){return document.getElementById(id);} // util

window.addEventListener('DOMContentLoaded', () => {
  Object.assign(els, {
  // playerId input removed; fixed player ID below
    scenario: qs('scenario'),
  // apiBase removed
    newGameBtn: qs('newGameBtn'),
    constraintsTable: qs('constraintsTable').querySelector('tbody'),
    freqTable: qs('freqTable').querySelector('tbody'),
    correlationsContainer: qs('correlationsContainer'),
    personAttributes: qs('personAttributes'),
    acceptBtn: qs('acceptBtn'),
    rejectBtn: qs('rejectBtn'),
    suggestion: qs('suggestion'),
    progressBars: qs('progressBars'),
    statusBar: qs('statusBar'),
    autoPlayToggle: qs('autoPlayToggle'),
  // autoDelay removed
    exportLogBtn: qs('exportLogBtn'),
  });

  loadSavedConfig();

  els.newGameBtn.addEventListener('click', newGame);
  els.acceptBtn.addEventListener('click', () => decide(true));
  els.rejectBtn.addEventListener('click', () => decide(false));
  els.autoPlayToggle.addEventListener('change', toggleAutoPlay);
  // delay control removed
  els.exportLogBtn.addEventListener('click', exportLog);

  document.addEventListener('keydown', e => {
    if(e.target.tagName === 'INPUT') return;
    if(e.key==='a' || e.key==='A' || e.key==='Enter') { if(!els.acceptBtn.disabled) decide(true); }
    else if(e.key==='r' || e.key==='R' || e.key==='Backspace') { if(!els.rejectBtn.disabled) decide(false); }
    else if(e.key==='n' || e.key==='N') newGame();
    else if(e.key===' ') { els.autoPlayToggle.checked=!els.autoPlayToggle.checked; toggleAutoPlay(); }
  });
});

function saveConfig(){
  const cfg = { scenario: els.scenario.value };
  localStorage.setItem('berghainCfgSolo', JSON.stringify(cfg));
}
function loadSavedConfig(){
  try { const cfg = JSON.parse(localStorage.getItem('berghainCfgSolo')); if(cfg){ els.scenario.value=cfg.scenario||'1'; } } catch{}
}

async function newGame(){
  saveConfig();
  resetState();
  const fixedPlayerId = '7e128072-91d2-440a-896b-df5724505841';
  const url = `${API_BASE}/new-game?scenario=${encodeURIComponent(els.scenario.value)}&playerId=${fixedPlayerId}`;
  setStatus('Creating game...');
  try {
    const res = await fetch(url);
    if(!res.ok) throw new Error('HTTP '+res.status);
    const data = await res.json();
    state.gameId = data.gameId;
    state.constraints = data.constraints || [];
    state.stats = data.attributeStatistics || null;
    state.attributeCounts = {};
    // Setup copula model
    if(state.stats?.relativeFrequencies){
      state.copulaAttrs = Object.keys(state.stats.relativeFrequencies);
      state.copulaMarginals = state.copulaAttrs.map(a=>state.stats.relativeFrequencies[a]);
      // Build correlation matrix
      state.copulaCorr = state.copulaAttrs.map(a=>state.copulaAttrs.map(b=>{
        if(a===b) return 1;
        return state.stats.correlations?.[a]?.[b] ?? state.stats.correlations?.[b]?.[a] ?? 0;
      }));
      updateCopulaProbs();
    }
    renderAll();
    setStatus('Game created. Fetching first person...');
    
  // Initialize dynamic constraint priorities
  updateConstraintPriorities();
    
    await fetchNext();
    els.exportLogBtn.disabled=false;
  } catch(err){
    setStatus('Error creating game: '+ err.message);
  }
}

function resetState(){
  state.gameId=null; state.constraints=[]; state.stats=null; state.admitted=0; state.rejected=0; state.person=null; state.attributeCounts={}; state.log=[]; stopAuto(); renderAll();
}

async function fetchNext(decision){
  if(!state.gameId) return;
  let url = `${API_BASE}/decide-and-next?gameId=${encodeURIComponent(state.gameId)}`;
  if(decision){
    url += `&personIndex=${decision.personIndex}&accept=${decision.accept}`;
  } else {
    url += `&personIndex=0`; // first person or refresh
  }
  try {
    const res = await fetch(url);
    if(!res.ok) throw new Error('HTTP '+res.status);
    const data = await res.json();
    if(data.status==='running'){
      state.admitted = data.admittedCount;
      state.rejected = data.rejectedCount;
      state.person = data.nextPerson;
      if(decision){ state.log.push({...decision, admitted: state.admitted, rejected: state.rejected}); }
      updateAttributeCounts(decision);
      renderAll();
      if(state.auto) scheduleAuto();
    } else if(data.status==='completed' || data.status==='failed'){
      state.person = null;
      if(decision){ state.log.push({...decision, endStatus: data.status, reason: data.reason}); }
      renderAll();
      setStatus(`Game ${data.status}. Rejections: ${data.rejectedCount}${data.reason? ' Reason: '+data.reason:''}`);
      stopAuto();
    }
  } catch(err){
    setStatus('Error: '+err.message);
    stopAuto();
  }
}

function updateAttributeCounts(decision){
  // Track all seen candidates, not just accepted
  const attrs = state.person?.attributes;
  if(!attrs) return;
  // Update attribute counts only for accepted
  if(decision && decision.accept) {
    Object.entries(attrs).forEach(([id,val]) => {
      if(val){ 
        state.attributeCounts[id] = (state.attributeCounts[id]||0) + 1; 
      }
    });
  }
  // Track observed frequencies for all candidates
  Object.entries(attrs).forEach(([id,val]) => {
    if(val){
      state.observedFreqs[id] = (state.observedFreqs[id]||0) + 1;
    }
  });
  state.totalObserved++;
  // Update adaptive probabilities every 50 observations
  if(state.totalObserved % 50 === 0) {
    updateAdaptiveProbabilities();
  }
  // Re-rank constraint priorities every 20 admits
  if(state.admitted % 20 === 0 && state.admitted > 0) {
    updateConstraintPriorities();
  }
  // Periodically update copula-based probabilities
  state.copulaUpdateCount++;
  if(state.copulaUpdateCount % state.copulaUpdateEvery === 0){
    updateCopulaProbs();
  }
}

function decide(accept){
  if(!state.person) return;
  const d = {personIndex: state.person.personIndex, accept};
  fetchNext(d);
}

function renderAll(){
  renderConstraints();
  renderFrequenciesBox();
  renderCorrelationsBox();
  renderPerson();
  renderProgress();
  renderWinProbability();
  updateButtons();
// Render relative frequencies in a separate box
function renderFrequenciesBox() {
  const freqContainer = document.getElementById('freqBox');
  freqContainer.innerHTML = '';
  const table = document.createElement('table');
  table.className = 'freq-table';
  const rel = state.stats?.relativeFrequencies || {};
  const tbody = document.createElement('tbody');
  Object.entries(rel).sort((a,b)=>a[0].localeCompare(b[0])).forEach(([attr,p]) => {
    const observed = state.attributeCounts[attr]||0;
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${attr}</td><td>${p.toFixed(3)}</td><td>${observed}</td>`;
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  freqContainer.appendChild(table);
}

// Render correlations in a separate box
function renderCorrelationsBox() {
  const corrContainer = document.getElementById('corrBox');
  corrContainer.innerHTML = '';
  if(!state.stats?.correlations) return;
  const corr = state.stats.correlations;
  const attrs = Array.from(new Set(Object.keys(corr).concat(...Object.values(corr).map(o=>Object.keys(o))))).sort();
  const table = document.createElement('table'); table.className='cor-matrix';
  const thead = document.createElement('thead');
  thead.innerHTML = '<tr><th></th>'+attrs.map(a=>`<th>${a}</th>`).join('')+'</tr>';
  table.appendChild(thead);
  const tbody = document.createElement('tbody');
  attrs.forEach(a => {
    const tr = document.createElement('tr');
    tr.innerHTML = `<th>${a}</th>` + attrs.map(b => {
      if(a===b) return '<td>-</td>';
      const v = corr[a]?.[b] ?? corr[b]?.[a] ?? 0;
      const cls = v>0.3? 'strong': v<-0.3? 'anti':'';
      return `<td class="${cls}">${v.toFixed(2)}</td>`;
    }).join('');
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  corrContainer.appendChild(table);
}

// Render probability of winning for the current scenario
function renderWinProbability() {
  const winBox = document.getElementById('winBox');
  if(!winBox) return;
  // Estimate win probability based on current deficits and adaptive probabilities
  let winProb = 1.0;
  state.constraints.forEach(c => {
    const have = state.attributeCounts[c.attribute] || 0;
    const p = state.adaptiveProbabilities[c.attribute] || state.stats?.relativeFrequencies?.[c.attribute] || 0.5;
    const remaining = state.venueSize - state.admitted;
    const expected = have + remaining * p;
    const prob = expected >= c.minCount ? 1 : Math.max(0, expected / c.minCount);
    winProb *= prob;
  });
  winBox.textContent = `Estimated probability of winning: ${(winProb*100).toFixed(1)}%`;
}
}

function renderConstraints(){
  const tbody = els.constraintsTable; tbody.innerHTML='';
  state.constraints.forEach(c => {
    const current = state.attributeCounts[c.attribute]||0;
    const needed = Math.max(0, c.minCount - current);
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${c.attribute}</td><td>${c.minCount}</td><td class="${needed? 'need':'good'}">${current}</td><td>${needed}</td>`;
    tbody.appendChild(tr);
  });
}

function renderFrequencies(){
  const tbody = els.freqTable; tbody.innerHTML='';
  if(!state.stats) return;
  const rel = state.stats.relativeFrequencies || {};
  Object.entries(rel).sort((a,b)=>a[0].localeCompare(b[0])).forEach(([attr,p]) => {
    const observed = state.attributeCounts[attr]||0;
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${attr}</td><td>${p.toFixed(3)}</td><td>${observed}</td>`;
    tbody.appendChild(tr);
  });
}

function renderCorrelations(){
  const container = els.correlationsContainer; container.innerHTML='';
  if(!state.stats?.correlations) return;
  const corr = state.stats.correlations;
  const attrs = Array.from(new Set(Object.keys(corr).concat(...Object.values(corr).map(o=>Object.keys(o))))).sort();
  const table = document.createElement('table'); table.className='cor-matrix';
  const thead = document.createElement('thead');
  thead.innerHTML = '<tr><th></th>'+attrs.map(a=>`<th>${a}</th>`).join('')+'</tr>';
  table.appendChild(thead);
  const tbody = document.createElement('tbody');
  attrs.forEach(a => {
    const tr = document.createElement('tr');
    tr.innerHTML = `<th>${a}</th>` + attrs.map(b => {
      if(a===b) return '<td>-</td>';
      const v = corr[a]?.[b] ?? corr[b]?.[a] ?? 0;
      const cls = v>0.3? 'strong': v<-0.3? 'anti':'';
      return `<td class="${cls}">${v.toFixed(2)}</td>`;
    }).join('');
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  container.appendChild(table);
}

function renderPerson(){
  const container = els.personAttributes; container.innerHTML='';
  if(!state.person){ els.suggestion.textContent=''; return; }
  const attrs = state.person.attributes || {};
  const neededSet = new Set(state.constraints.filter(c => (state.attributeCounts[c.attribute]||0) < c.minCount).map(c=>c.attribute));
  Object.entries(attrs).forEach(([attr,val]) => {
    const div = document.createElement('div');
    div.className='attr-pill'+(val?' positive':'')+(val && neededSet.has(attr)?' needed':'');
    div.textContent = `${attr}:${val?1:0}`;
    container.appendChild(div);
  });
  const suggestion = heuristicSuggestAccept(attrs, neededSet);
  els.suggestion.textContent = suggestion.reason;
  els.suggestion.className = 'badge ' + (suggestion.accept? 'good':'need');
}

function heuristicSuggestAccept(attrs, neededSet){
  // ================= CORE METRICS =================
  const remainingSlots = state.venueSize - state.admitted;
  const rejectionBudgetLeft = state.rejectionBudget - state.rejected;
  const rejectionRatio = state.rejected / Math.max(state.rejectionBudget,1);

  // Compute current & expected deficits (and persist expected deficits)
  const {currentDeficits, expectedDeficits} = computeDeficits(remainingSlots);
  state.expectedDeficits = expectedDeficits;

  // Identify current deficit attributes first
  const deficitAttrs = Object.keys(currentDeficits).filter(a=>currentDeficits[a]>0);
  const helpsDeficit = deficitAttrs.filter(a => attrs[a]);
  
  // Phase classification - stricter transition to mid game
  let phase;
  if(remainingSlots <= 0) return {accept:false, reason:'No remaining slots'};
  if(rejectionBudgetLeft <= 0) return {accept:true, reason:'Forced accept (rejection budget exhausted)'};
  if(remainingSlots < 120) phase = 'endgame';
  else if(state.admitted < 300 || Object.values(currentDeficits).some(v=>v>v*0.1)) phase = 'early'; // Stay in early longer
  else if(Object.values(currentDeficits).some(v=>v>0)) phase = 'mid';
  else phase = 'late';

  // Identify hard deficits (rare attributes with large shortfall)
  const hardDeficits = deficitAttrs.filter(a => {
    const freq = state.stats?.relativeFrequencies?.[a] || 0.5;
    return freq < 0.18 && currentDeficits[a] > 0;
  });

  // Early game: ULTRA-aggressive rare attribute hoarding
  if(phase === 'early') {
    // ABSOLUTE AUTO-ACCEPT for creative (6.2% frequency - ultra rare)
    if(attrs.creative) {
      return {accept:true, reason:'Early: MANDATORY accept creative (ultra-rare 6.2%)'};
    }
    
    // ABSOLUTE AUTO-ACCEPT for berlin_local (39.8% frequency but large requirement)
    if(attrs.berlin_local) {
      return {accept:true, reason:'Early: MANDATORY accept berlin_local (critical deficit)'};
    }
    
    // STRICT VETO: Reject techno_lover if berlin_local deficit is large
    if(attrs.techno_lover && currentDeficits.berlin_local > 400) {
      return {accept:false, reason:'Early: VETO techno_lover (berlin_local deficit too large)'};
    }
    
    // STRICT VETO: Reject candidates who help zero deficits
    if(helpsDeficit.length === 0) {
      return {accept:false, reason:'Early: VETO no deficit help'};
    }
    
    // For other candidates, only accept if they help multiple deficits or rare attributes
    const rareHelp = helpsDeficit.filter(a => {
      const freq = state.stats?.relativeFrequencies?.[a] || 0.5;
      return freq < 0.50; // Any below-average frequency
    });
    
    if(rareHelp.length === 0 && helpsDeficit.length < 2) {
      return {accept:false, reason:'Early: insufficient help quality'};
    }
  }

  // Correlation veto: ABSOLUTE veto system for techno_lover
  if(phase === 'early' || phase === 'mid') {
    // ABSOLUTE ACCEPT for creative regardless of other attributes (ultra-rare 6.2%)
    if(attrs.creative) {
      return {accept:true, reason:'MANDATORY: creative is ultra-rare (6.2%)'};
    }
    
    // ABSOLUTE ACCEPT for berlin_local when deficit is significant
    if(attrs.berlin_local && currentDeficits.berlin_local > 50) {
      return {accept:true, reason:'MANDATORY: berlin_local needed (corr conflict with techno)'};
    }
    
    // ABSOLUTE VETO for techno_lover when berlin_local deficit is critical
    if(attrs.techno_lover && currentDeficits.berlin_local > 150) {
      return {accept:false, reason:`ABSOLUTE VETO: techno_lover blocks berlin_local (deficit=${currentDeficits.berlin_local})`};
    }
  }

  // Mid game: Crisis management for rare attributes
  if(phase === 'mid') {
    // Calculate deficit ratios for crisis detection
    const creativeDeficitRatio = currentDeficits.creative / 300;
    const berlinDeficitRatio = currentDeficits.berlin_local / 750;
    
    // CREATIVE CRISIS: If creative deficit > 60%, only accept creative or exceptional candidates
    if(creativeDeficitRatio > 0.6) {
      if(attrs.creative) {
        return {accept:true, reason:'Mid: CREATIVE CRISIS - mandatory accept'};
      }
      if(helpsDeficit.length < 3) { // Need to help 3+ deficits to override creative crisis
        return {accept:false, reason:'Mid: CREATIVE CRISIS - need creative or exceptional help'};
      }
    }
    
    // BERLIN_LOCAL CRISIS: If deficit > 50%, veto techno_lover completely
    if(berlinDeficitRatio > 0.5) {
      if(attrs.techno_lover) {
        return {accept:false, reason:'Mid: BERLIN CRISIS - absolute techno_lover veto'};
      }
      if(!attrs.berlin_local && helpsDeficit.length === 0) {
        return {accept:false, reason:'Mid: BERLIN CRISIS - need berlin_local or deficit help'};
      }
    }
    
    // Normal mid-game: must help at least one deficit
    if(helpsDeficit.length === 0) {
      return {accept:false, reason:'Mid: must help at least one deficit'};
    }
  }

  // Unified endgame evaluation first for terminal phase
  if(phase === 'endgame'){
    const endgameDecision = unifiedEndgameDecision(attrs, currentDeficits, expectedDeficits, remainingSlots);
    if(endgameDecision) return endgameDecision; // already structured
  }

  // ================= SCORING COMPONENTS =================
  // 1. Scarcity / deficit help score
  let scarcityScore = 0;
  deficitAttrs.forEach(a=>{
    if(attrs[a]){
      const needed = currentDeficits[a];
      const p = getAdaptiveProbability(a);
      const rarity = Math.min(1/Math.max(p,1e-4), 25); // cap extreme
      scarcityScore += 0.6 * rarity + Math.min(needed,3); // weight by need
    }
  });

  // Rare attribute bonus: if candidate has any rare attribute in deficit, add strong bonus and lower threshold
  let rareBonus = 0;
  let rareHas = false;
  helpsDeficit.forEach(a => {
    const freq = state.stats?.relativeFrequencies?.[a] || 0.5;
    if(freq < 0.20) { // Increased threshold from 0.15
      // Much larger bonus scaling for early game
      const scaledBonus = Math.min(80, Math.max(20, Math.round(50/freq))); // Increased from 40/freq
      rareBonus += scaledBonus;
      rareHas = true;
    }
  });

  // Multi-constraint bonus (stronger for rare attributes)
  let multiBonus = 0;
  if(helpsDeficit.length >= 2) {
    multiBonus = 6 + 2 * (helpsDeficit.length-2);
    // If any rare attribute present, boost further
    if(rareHas) multiBonus += 6;
  }

  // Early veto: if candidate helps zero deficits and any deficit is >30% of its min, auto-reject
  const largestDeficit = deficitAttrs.length ? Math.max(...deficitAttrs.map(a=>currentDeficits[a]/(state.constraints.find(c=>c.attribute===a)?.minCount||1))) : 0;
  if(helpsDeficit.length === 0 && largestDeficit > 0.3 && remainingSlots > 50) {
    return {accept:false, reason:'Rejected: does not help any large deficit'};
  }
  // If there are large deficits and candidate doesn't help any, apply penalty
  const avgDeficit = deficitAttrs.length ? deficitAttrs.reduce((s,a)=>s+currentDeficits[a],0)/deficitAttrs.length : 0;
  let deficitPenalty = 0;
  if(avgDeficit > 10 && !helpsDeficit && remainingSlots > 50) {
    deficitPenalty = -8; // strong penalty for not helping when deficits are large
  }

  // 2. Projected deficit mitigation (future risk reduction)
  let projectionScore = 0;
  Object.keys(expectedDeficits).forEach(a=>{
    if(expectedDeficits[a] > 0 && attrs[a]){
      const p = getAdaptiveProbability(a);
      projectionScore += Math.min( expectedDeficits[a] * (1 + (0.5 - p)), 8 );
    }
  });

  // 3. Correlation bonus (synergy with other helpful attrs)
  const corrBonus = correlationSynergy(attrs, deficitAttrs) + calculateCorrelationBonus(attrs, deficitAttrs);

  // 4. Constraint priority influence
  let priorityInfluence = 0;
  Object.entries(state.constraintPriorities).forEach(([a,score])=>{
    if(attrs[a]) priorityInfluence += Math.min(score, 20) * 0.4; // scaled
  });

  // 5. Rejection budget scaling (be stricter early if budget low)
  let budgetModifier = 0;
  const budgetLeftRatio = (state.rejectionBudget - state.rejected) / Math.max(state.rejectionBudget,1);
  if(budgetLeftRatio < 0.15) budgetModifier -= 5; // almost out of rejections
  else if(budgetLeftRatio < 0.30) budgetModifier -= 2;
  else if(budgetLeftRatio > 0.55) budgetModifier += 1; // plenty of budget

  // 6. Monte Carlo feasibility delta (lookahead) - only if constraints exist
  let mcDelta = 0;
  if(state.constraints.length){
    const mc = monteCarloFeasibilityDelta(attrs, remainingSlots, 80);
    mcDelta = mc.deltaFeasible * 25; // scale difference into score space
  }

  // 7. Baseline acceptance bias (avoid stalling when no deficits)
  let baseline = 0;
  // Only allow baseline in very late game when deficits are under control
  if(phase === 'late' && deficitAttrs.length === 0) {
    baseline = Object.values(attrs).filter(v=>v).length * 1.0; // Reduced from 1.5
  }
  // Small endgame baseline only
  if(phase === 'endgame' && remainingSlots < 50) {
    baseline = Object.values(attrs).filter(v=>v).length * 0.5;
    if(deficitAttrs.length===0) baseline += 2; // encourage filling
  }

  // Composite score
  const totalScore = scarcityScore + projectionScore + corrBonus + priorityInfluence + budgetModifier + mcDelta + baseline + deficitPenalty + multiBonus + rareBonus;

  // Dynamic threshold based on phase - much stricter early game
  const avgPriority = (()=>{
    const vals = Object.values(state.constraintPriorities); if(!vals.length) return 0; return vals.reduce((a,b)=>a+b,0)/vals.length; })();
  let threshold = 6;
  
  if(phase==='early') {
    // Lower threshold but still selective - focus on rare attribute bonus to push through
    threshold = 10 + Math.min(avgDeficit/80, 8) + Math.min(largestDeficit*10, 10);
    // Massive bonus for rare attributes to ensure they pass
    if(rareHas) threshold = Math.max(2, threshold - 15); // Increased reduction from 12
  }
  else if(phase==='mid') {
    threshold = 8 + Math.min(avgDeficit/80, 6) + Math.min(largestDeficit*8, 6) - Math.min(avgPriority/20, 3);
    if(rareHas) threshold = Math.max(3, threshold - 8);
  }
  else if(phase==='late') {
    threshold = 6 + Math.min(avgDeficit/120, 5) + Math.min(largestDeficit*8, 6) - Math.min(avgPriority/25, 2);
    if(rareHas) threshold = Math.max(3, threshold - 5);
  }

  let feasible = true;
  // Only enforce strict feasibility in endgame phase
  if(phase === 'endgame') {
    feasible = isAdmitFeasible(attrs, remainingSlots);
  }
  const accept = totalScore >= threshold && feasible;
  // Debug: log decision details to console
  console.log('[Berghain Decision]', {
    phase,
    totalScore,
    threshold,
    feasible,
    scarcityScore,
    projectionScore,
    corrBonus,
    priorityInfluence,
    budgetModifier,
    mcDelta,
    baseline,
    attrs,
    neededSet,
    currentDeficits,
    expectedDeficits
  });
  const reason = `phase=${phase} score=${totalScore.toFixed(2)} (thr=${threshold.toFixed(2)}) feasible=${feasible} parts: scarcity=${scarcityScore.toFixed(2)} proj=${projectionScore.toFixed(2)} corr=${corrBonus.toFixed(2)} priority=${priorityInfluence.toFixed(2)} budget=${budgetModifier.toFixed(2)} mc=${mcDelta.toFixed(2)} baseline=${baseline.toFixed(2)}`;
  return {accept, reason};
}

// Unified Endgame Decision Logic
function unifiedEndgameDecision(attrs, currentDeficits, expectedDeficits, remainingSlots){
  const activeDeficits = Object.keys(currentDeficits).filter(a=>currentDeficits[a]>0);
  const criticalExpected = Object.keys(expectedDeficits).filter(a=>expectedDeficits[a]>0);
  // If no current or projected deficits, accept to fill
  if(activeDeficits.length===0 && criticalExpected.length===0){
    return {accept:true, reason:'Endgame: all constraints satisfied, filling seats'};
  }
  // Count how many deficits candidate helps
  const helpsNow = activeDeficits.filter(a=>attrs[a]).length;
  const helpsExpected = criticalExpected.filter(a=>attrs[a]).length;
  if(helpsNow===0 && helpsExpected===0){
    return {accept:false, reason:`Endgame: does not help ${activeDeficits.length||criticalExpected.length} deficits`};
  }
  // Dynamic urgency derived from priorities
  const prioritySum = Object.entries(state.constraintPriorities)
    .filter(([a])=>activeDeficits.includes(a) || criticalExpected.includes(a))
    .reduce((s,[,v])=>s+v,0);
  const urgency = prioritySum / Math.max(remainingSlots,1);
  // Rare attribute boost
  let rareBoost = 0;
  Object.keys(attrs).forEach(a=>{
    if(attrs[a]){
      const baseP = state.adaptiveProbabilities[a] || state.stats?.relativeFrequencies?.[a];
      if(baseP!=null && baseP < 0.12 && (activeDeficits.includes(a) || criticalExpected.includes(a))) rareBoost += 1.5;
    }
  });
  const composite = helpsNow*2 + helpsExpected + urgency + rareBoost;
  // New tiered policy
  if(remainingSlots < 30){
    if(helpsNow>0 || helpsExpected>0) return {accept:true, reason:`Endgame <30: direct deficit help (helpsNow=${helpsNow}, expected=${helpsExpected})`};
    return {accept:false, reason:'Endgame <30: no direct deficit help'};
  }
  if(remainingSlots < 100){
    if(composite >= 3.0) return {accept:true, reason:`Endgame 30-100: composite ${composite.toFixed(2)}`};
    return {accept:false, reason:`Endgame 30-100: composite low (${composite.toFixed(2)})`};
  }
  if(composite >= 2.5 || remainingSlots < 120){
    return {accept:true, reason:`Late phase: composite ${composite.toFixed(2)}`};
  }
  return {accept:false, reason:`Late phase: composite too low (${composite.toFixed(2)})`};
}

// -------- Helper: adaptive probability for attribute --------
function getAdaptiveProbability(attr){
  if(state.attrProb && state.attrProb[attr] != null) return state.attrProb[attr];
  if(state.adaptiveProbabilities && state.adaptiveProbabilities[attr] != null) return state.adaptiveProbabilities[attr];
  if(state.stats?.relativeFrequencies?.[attr] != null) return state.stats.relativeFrequencies[attr];
  return 0.5;
}

// -------- Compute current & expected deficits --------
function computeDeficits(remainingSlots){
  const currentDeficits = {};
  const expectedDeficits = {};
  state.constraints.forEach(c=>{
    const have = state.attributeCounts[c.attribute] || 0;
    const p = getAdaptiveProbability(c.attribute);
    currentDeficits[c.attribute] = Math.max(0, c.minCount - have);
    const expected = have + remainingSlots * p;
    expectedDeficits[c.attribute] = Math.max(0, c.minCount - expected);
  });
  return {currentDeficits, expectedDeficits};
}

// -------- Monte Carlo feasibility delta (accept vs reject) --------
function monteCarloFeasibilityDelta(candidateAttrs, remainingSlots, runs){
  // Use copula-based correlated samples for rollouts if available
  if(!runs){
    if(remainingSlots < 50) runs = 50; else if(remainingSlots < 150) runs = 70; else runs = 90;
  }
  const attrs = state.copulaAttrs;
  const useCopula = attrs && attrs.length && state.copulaCorr && state.copulaCorr.length;
  // Pre-generate copula samples for all rollouts
  let copulaSamples = [];
  if(useCopula){
    // Cholesky decomposition
    function cholesky(A){
      const n = A.length, L = Array(n).fill().map(()=>Array(n).fill(0));
      for(let i=0;i<n;i++){
        for(let j=0;j<=i;j++){
          let sum = 0;
          for(let k=0;k<j;k++) sum += L[i][k]*L[j][k];
          L[i][j] = (i===j)? Math.sqrt(Math.max(A[i][i]-sum,0)) : (1/(L[j][j]||1))*(A[i][j]-sum);
        }
      }
      return L;
    }
    const marginals = state.copulaMarginals;
    const corr = state.copulaCorr;
    const L = cholesky(corr);
    // Generate samples for all runs * slots
    for(let r=0; r<runs*remainingSlots; r++){
      // Box-Muller for normals
      const norm = [];
      for(let i=0; i<attrs.length; i+=2) {
        let u = 0, v = 0;
        while(u === 0) u = Math.random();
        while(v === 0) v = Math.random();
        const rad = Math.sqrt(-2.0 * Math.log(u));
        norm.push(rad * Math.cos(2.0 * Math.PI * v));
        if(norm.length < attrs.length) norm.push(rad * Math.sin(2.0 * Math.PI * v));
      }
      // Correlate
      const x = Array(attrs.length).fill(0);
      for(let i=0;i<attrs.length;i++){
        for(let j=0;j<=i;j++) x[i] += L[i][j]*norm[j];
      }
      // Map to binary attributes
      const thresholds = marginals.map(p=>normalInvCDF(p));
      const sample = {};
      for(let i=0;i<attrs.length;i++){
        sample[attrs[i]] = x[i]<thresholds[i]?1:0;
      }
      copulaSamples.push(sample);
    }
  }
  let totalDeficitAccept = 0, totalDeficitReject = 0;
  for(let mode=0; mode<2; mode++){
    const admit = mode===0; // simulate accept first
    for(let r=0; r<runs; r++){
      const counts = {...state.attributeCounts};
      let slots = remainingSlots;
      if(admit){
        Object.entries(candidateAttrs).forEach(([a,v])=>{ if(v) counts[a]=(counts[a]||0)+1; });
        slots--; if(slots < 0) slots=0;
      }
      for(let i=0;i<slots;i++){
        if(useCopula){
          // Use correlated sample for this run/slot
          const sample = copulaSamples[r*remainingSlots + i];
          Object.entries(sample).forEach(([a,v])=>{ if(v) counts[a]=(counts[a]||0)+1; });
        } else {
          // Fallback: independent Bernoulli
          state.constraints.forEach(c=>{
            const p = getAdaptiveProbability(c.attribute);
            if(Math.random()<p){ counts[c.attribute] = (counts[c.attribute]||0)+1; }
          });
        }
      }
      // Soft feasibility: sum negative deficits
      let totalDeficit = 0;
      for(const c of state.constraints){
        const have = counts[c.attribute]||0;
        const deficit = c.minCount - have;
        if(deficit > 0) totalDeficit += deficit;
      }
      if(admit){ totalDeficitAccept += totalDeficit; } else { totalDeficitReject += totalDeficit; }
      // Debug: log each run's result, attribute probabilities, and constraint requirements
      if(r < 3 && mode === 0) {
        const probs = state.constraints.map(c=>({attr:c.attribute, p:getAdaptiveProbability(c.attribute), min:c.minCount}));
        console.log(`[MC run ${r} ${admit?'accept':'reject'}]`, counts, `totalDeficit=${totalDeficit}`, probs);
      }
    }
  }
  // Average negative deficit per run (lower is better)
  const avgDeficitAccept = totalDeficitAccept / runs;
  const avgDeficitReject = totalDeficitReject / runs;
  const deltaFeasibleSoft = avgDeficitReject - avgDeficitAccept; // positive means accept helps more
  console.log("MC delta (soft)", avgDeficitAccept, avgDeficitReject, deltaFeasibleSoft);
  return {acceptRate: avgDeficitAccept, rejectRate: avgDeficitReject, deltaFeasible: deltaFeasibleSoft};
  const acceptRate = feasibleAccept / runs;
  const rejectRate = feasibleReject / runs;
  const deltaFeasible = (feasibleAccept - feasibleReject)/runs;
  console.log("MC delta", acceptRate, rejectRate, deltaFeasible);
  return {acceptRate, rejectRate, deltaFeasible};
}

// -------- Correlation synergy using state.copulaCorr if available --------
function correlationSynergy(attrs, deficitAttrs){
  if(!state.copulaAttrs.length || !state.copulaCorr.length) return 0;
  const attrIndex = {}; state.copulaAttrs.forEach((a,i)=>attrIndex[a]=i);
  let bonus = 0; const active = Object.entries(attrs).filter(([a,v])=>v).map(([a])=>a);
  for(let i=0;i<active.length;i++){
    for(let j=i+1;j<active.length;j++){
      const ai = attrIndex[active[i]], aj = attrIndex[active[j]]; if(ai==null||aj==null) continue;
      const corr = state.copulaCorr[ai][aj]; if(corr>0.25) bonus += 0.5*corr;
    }
  }
  const helpsDeficits = active.filter(a=>deficitAttrs.includes(a)).length; if(helpsDeficits>=2) bonus += helpsDeficits;
  return Math.max(-5, Math.min(5, bonus));
}

// -------- Feasibility projection for admitting candidate --------
function isAdmitFeasible(candidateAttrs, remainingSlots){
  for(const c of state.constraints){
    const have = state.attributeCounts[c.attribute] || 0;
    const add = candidateAttrs[c.attribute]?1:0;
    const p = getAdaptiveProbability(c.attribute);
    const expected = have + add + (remainingSlots-1)*p;
    if(expected < c.minCount) return false;
  }
  return true;
}

// -------- Strict endgame optimizer (<100 slots) --------

// Copula-based conditional probability estimation
function updateCopulaProbs(){
  // Gaussian copula simulation
  if(!state.copulaAttrs.length) return;
  const N = 2000; // simulation count
  const marginals = state.copulaMarginals;
  const attrs = state.copulaAttrs;
  const corr = state.copulaCorr;
  // Cholesky decomposition
  function cholesky(A){
    const n = A.length, L = Array(n).fill().map(()=>Array(n).fill(0));
    for(let i=0;i<n;i++){
      for(let j=0;j<=i;j++){
        let sum = 0;
        for(let k=0;k<j;k++) sum += L[i][k]*L[j][k];
        L[i][j] = (i===j)? Math.sqrt(Math.max(A[i][i]-sum,0)) : (1/(L[j][j]||1))*(A[i][j]-sum);
      }
    }
    return L;
  }
  // Generate N samples
  const L = cholesky(corr);
  const Z = Array(N).fill().map(() => {
    // Efficient Box-Muller: generate pairs of normals
    const norm = [];
    for(let i=0; i<attrs.length; i+=2) {
      let u = 0, v = 0;
      while(u === 0) u = Math.random();
      while(v === 0) v = Math.random();
      const r = Math.sqrt(-2.0 * Math.log(u));
      norm.push(r * Math.cos(2.0 * Math.PI * v));
      if(norm.length < attrs.length) norm.push(r * Math.sin(2.0 * Math.PI * v));
    }
    // Correlate
    const x = Array(attrs.length).fill(0);
    for(let i=0;i<attrs.length;i++){
      for(let j=0;j<=i;j++) x[i] += L[i][j]*norm[j];
    }
    return x;
  });
  // Map to binary attributes
  const thresholds = marginals.map(p=>normalInvCDF(p));
  const samples = Z.map(z=>z.map((zi,i)=>zi<thresholds[i]?1:0));
  // Estimate unconditional marginals for each attribute
  const q = {};
  for(const s of samples){
    for(const [i,a] of attrs.entries()){
      if(!q[a]) q[a]=0;
      if(s[i]) q[a]++;
    }
  }
  for(const a of attrs){
    state.attrProb[a] = q[a]/N;
  }
}

// Normal inverse CDF (approx)
function normalInvCDF(p){
  // Abramowitz & Stegun formula 26.2.23
  if(p<=0) return -Infinity;
  if(p>=1) return Infinity;
  const a1=-39.6968302866538, a2=220.946098424521, a3=-275.928510446969, a4=138.357751867269, a5=-30.6647980661472, a6=2.50662827745924;
  const b1=-54.4760987982241, b2=161.585836858041, b3=-155.698979859887, b4=66.8013118877197, b5=-13.2806815528857;
  const c1=-0.00778489400243029, c2=-0.322396458041136, c3=-2.40075827716184, c4=-2.54973253934373, c5=4.37466414146497, c6=2.93816398269878;
  const d1=0.00778469570904146, d2=0.32246712907004, d3=2.445134137143, d4=3.75440866190742;
  const plow=0.02425, phigh=1-plow;
  let q, r;
  if(p<plow){
    q=Math.sqrt(-2*Math.log(p));
    return (((((c1*q+c2)*q+c3)*q+c4)*q+c5)*q+c6)/((((d1*q+d2)*q+d3)*q+d4)*q+1);
  } else if(phigh<p){
    q=Math.sqrt(-2*Math.log(1-p));
    return -(((((c1*q+c2)*q+c3)*q+c4)*q+c5)*q+c6)/((((d1*q+d2)*q+d3)*q+d4)*q+1);
  } else {
    q=p-0.5; r=q*q;
    return (((((a1*r+a2)*r+a3)*r+a4)*r+a5)*r+a6)*q/(((((b1*r+b2)*r+b3)*r+b4)*r+b5)*r+1);
  }
}

// Dynamic constraint difficulty ranking per specification:
// difficulty = (needed / remaining_slots) / probability
function updateConstraintPriorities(){
  const remainingSlots = state.venueSize - state.admitted;
  if(remainingSlots <= 0) return;
  state.constraints.forEach(c=>{
    const have = state.attributeCounts[c.attribute] || 0;
    const needed = Math.max(0, c.minCount - have);
    const p = getAdaptiveProbability(c.attribute);
    const raw = needed===0 ? 0.1 : (needed / remainingSlots) / Math.max(p,1e-6);
    // Smooth & cap
    const newScore = Math.min(raw, 50);
    if(state.constraintPriorities[c.attribute] != null){
      state.constraintPriorities[c.attribute] = 0.5 * state.constraintPriorities[c.attribute] + 0.5 * newScore;
    } else {
      state.constraintPriorities[c.attribute] = newScore;
    }
  });
}

// DYNAMIC ATTRIBUTE LEARNING - update probabilities based on observations
function updateAdaptiveProbabilities() {
  Object.keys(state.observedFreqs).forEach(attr => {
    const observed = state.observedFreqs[attr];
    const total = state.totalObserved;
    const observedFreq = observed / total;
    const priorFreq = state.stats?.relativeFrequencies?.[attr] || 0.5;
    
    // Bayesian update: weight observed vs prior based on sample size
    const confidence = Math.min(total / 200, 0.8); // Max 80% confidence
    state.adaptiveProbabilities[attr] = 
      (1 - confidence) * priorFreq + confidence * observedFreq;
  });
}

// CORRELATION MATRIX EXPLOITATION
function calculateCorrelationBonus(attrs, criticalAttrs) {
  if(!state.stats?.correlations) return 0;
  
  let bonus = 0;
  Object.entries(attrs).forEach(([attr1, hasAttr]) => {
    if(!hasAttr) return;
    criticalAttrs.forEach(attr2 => {
      const corr = state.stats.correlations[attr1]?.[attr2] || 
                   state.stats.correlations[attr2]?.[attr1] || 0;
      if(corr > 0.3)       bonus +=  2 * corr;    // strong positive helps
      else if(corr < -0.3) bonus +=  2 * corr;    // strong negative hurts (note: corr is negative)
      else if(corr < 0)    bonus +=      corr;    // mild negative: small penalty
      // small positive ~0: ignore
    });
  });
  // clamp
  if(bonus > 5)  bonus = 5;
  if(bonus < -5) bonus = -5;
  return bonus;
}

// ENDGAME OPTIMIZATION ENGINE

function renderProgress(){
  const div = els.progressBars; div.innerHTML='';
  const totalBar = makeProgressBar('Admitted', state.admitted/state.venueSize, `${state.admitted}/${state.venueSize}`);
  div.appendChild(totalBar.wrapper);
  state.constraints.forEach(c => {
    const current = state.attributeCounts[c.attribute]||0;
    const pct = Math.min(1, current / c.minCount);
    const label = `${c.attribute} ${current}/${c.minCount}`;
    const bar = makeProgressBar(label, pct, null, current>=c.minCount);
    div.appendChild(bar.wrapper);
  });
  setStatus(`Game: ${state.gameId||'-'} | Admitted ${state.admitted} | Rejected ${state.rejected} | Budget: ${state.rejectionBudget - state.rejected} | Priorities: ${Object.keys(state.constraintPriorities).length}`);
}

function makeProgressBar(label, pct, rightLabel, good){
  const wrap = document.createElement('div');
  const lab = document.createElement('div'); lab.className='progress-label';
  lab.innerHTML = `<span>${label}</span><span>${rightLabel||Math.round(pct*100)+'%'}</span>`;
  const bar = document.createElement('div'); bar.className='progress-bar';
  const span = document.createElement('span'); span.style.width=(pct*100)+'%'; if(good) span.classList.add('good');
  bar.appendChild(span); wrap.appendChild(lab); wrap.appendChild(bar);
  return {wrapper: wrap};
}

function updateButtons(){
  const running = !!state.person;
  els.acceptBtn.disabled = !running;
  els.rejectBtn.disabled = !running;
}

function setStatus(msg){ els.statusBar.textContent=msg; }

function toggleAutoPlay(){
  state.auto = els.autoPlayToggle.checked;
  if(state.auto){ scheduleAuto(); } else { stopAuto(); }
}
function scheduleAuto(){
  clearTimeout(state.autoTimer);
  if(!state.auto) return;
  if(!state.person) return;
  const neededSet = new Set(state.constraints.filter(c => (state.attributeCounts[c.attribute]||0) < c.minCount).map(c=>c.attribute));
  const suggestion = heuristicSuggestAccept(state.person.attributes||{}, neededSet);
  state.autoTimer = setTimeout(()=> decide(suggestion.accept), 0);
}
function stopAuto(){
  state.auto=false; els.autoPlayToggle.checked=false; clearTimeout(state.autoTimer); state.autoTimer=null;
}

function exportLog(){
  const blob = new Blob([JSON.stringify(state.log,null,2)], {type:'application/json'});
  const a = document.createElement('a'); a.href=URL.createObjectURL(blob); a.download=`berghain-game-${state.gameId}.json`; a.click();
}
