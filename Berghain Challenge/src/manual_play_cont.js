// Manual Play UI Logic (Continue Mode)
const M = {
  gameId: null,
  constraints: [],
  stats: null,
  counts: {},
  admitted: 0,
  rejected: 0,
  venueSize: 1000,
  current: null,
  log: [],
  playerId: '7e128072-91d2-440a-896b-df5724505841',
  rejectionBudget: 20000,
  charts: {constraints:null, capacity:null},
};

const API = 'http://localhost:8080';

// Auto mode logic for scenario 1
function tryAutoMode(){
  if(!M.current || !E.autoModeToggle || !E.autoModeToggle.checked) return;
  // Only for scenario 1
  if(E.scenarioSel.value !== '1') return;
  const attrs = Object.entries(M.current.attributes||{}).filter(([,v])=>v).map(([a])=>a);
  // Get scenario 1 constraint attributes
  const scenario1Attrs = M.constraints.map(c=>c.attribute);
  const hasAny = attrs.some(a=>scenario1Attrs.includes(a));
  if(attrs.length === 0){
    decide(false); // auto reject
  }else if(hasAny){
    decide(true); // auto accept
  }
}

// Elements
const E = {};
function el(id){ return document.getElementById(id); }

document.addEventListener('DOMContentLoaded', ()=>{
  Object.assign(E, {
    gameIdInput: el('gameIdInput'), continueBtn: el('continueBtn'),
    scenarioSel: el('scenarioSel'), startBtn: el('startBtn'), resetBtn: el('resetBtn'),
    gameStatus: el('gameStatus'), constraintsTbl: el('constraintsTbl').querySelector('tbody'),
    progressWrap: el('progressWrap'), personBox: el('personBox'), acceptBtn: el('acceptBtn'),
    rejectBtn: el('rejectBtn'), skipBtn: el('skipBtn'), logBox: el('logBox'), exportBtn: el('exportBtn'),
    phaseBadge: el('phaseBadge'), statsGrid: el('statsGrid'), toggleLog: el('toggleLog'), notes: el('notes'),
    autoModeToggle: el('autoModeToggle')
  });
  E.suggestionBadge = el('suggestionBadge');
  E.overviewMetrics = el('overviewMetrics');
  E.constraintsChart = document.getElementById('constraintsChart');
  E.capacityChart = document.getElementById('capacityChart');

  E.continueBtn.addEventListener('click', continueGame);
  E.startBtn.addEventListener('click', startGame);
  E.resetBtn.addEventListener('click', resetGame);
  E.acceptBtn.addEventListener('click', ()=> decide(true));
  E.rejectBtn.addEventListener('click', ()=> decide(false));
  E.skipBtn.addEventListener('click', skipPerson);
  E.exportBtn.addEventListener('click', exportLog);
  E.toggleLog.addEventListener('click', toggleLog);

  if(E.autoModeToggle){
    E.autoModeToggle.addEventListener('change', ()=>{
      if(E.autoModeToggle.checked) tryAutoMode();
    });
  }

  // Auto-fill game ID from URL params
  const urlParams = new URLSearchParams(window.location.search);
  const gameId = urlParams.get('gameId');
  if(gameId && E.gameIdInput){
    E.gameIdInput.value = gameId;
  }

  document.addEventListener('keydown', e => {
    if(e.target.tagName === 'TEXTAREA' || e.target.tagName === 'INPUT') return;
    if(e.key === 'Enter') { if(!E.acceptBtn.disabled) decide(true); }
    else if(e.key === 'Backspace') { if(!E.rejectBtn.disabled) decide(false); }
    else if(e.key.toLowerCase() === 's') { if(!E.skipBtn.disabled) skipPerson(); }
    else if(e.key.toLowerCase() === 'n') { startGame(); }
    else if(e.key.toLowerCase() === 'c') { continueGame(); }
    else if(e.key.toLowerCase() === 'l') { toggleLog(); }
  });
});

function status(msg){ E.gameStatus.textContent = msg; }
function resetGame(){ Object.assign(M, {gameId:null,constraints:[],stats:null,counts:{},admitted:0,rejected:0,current:null,log:[]}); renderAll(); status('Reset.'); }

async function continueGame(){
  const gameId = E.gameIdInput.value.trim();
  if(!gameId){
    status('Enter a game ID to continue');
    return;
  }
  
  resetGame();
  M.gameId = gameId;
  status('Continuing game...');
  
  try{
    // Try to get game state first
    const stateUrl = `${API}/game-state?gameId=${gameId}`;
    const stateRes = await fetch(stateUrl);
    if(stateRes.ok){
      const stateData = await stateRes.json();
      M.constraints = stateData.constraints||[];
      M.stats = stateData.attributeStatistics||null;
      M.admitted = stateData.admittedCount||0;
      M.rejected = stateData.rejectedCount||0;
      // Reconstruct counts from admitted people if available
      if(stateData.admittedPeople){
        M.counts = {};
        stateData.admittedPeople.forEach(person => {
          Object.entries(person.attributes||{}).forEach(([attr,val])=>{
            if(val) M.counts[attr] = (M.counts[attr]||0)+1;
          });
        });
      }
    }
    
    // Then try to get next person
    await fetchNext();
    E.continueBtn.disabled = true;
    E.startBtn.disabled = true; 
    E.resetBtn.disabled = false; 
    E.exportBtn.disabled = false;
    status('Game continued successfully');
  }catch(err){ 
    status('Error continuing game: '+err.message); 
    console.error('Continue error:', err);
  }
}

async function startGame(){
  resetGame();
  const url = `${API}/new-game?scenario=${encodeURIComponent(E.scenarioSel.value)}&playerId=${M.playerId}`;
  status('Starting new game...');
  try{
    const r = await fetch(url); if(!r.ok) throw new Error(r.status);
    const data = await r.json();
    M.gameId = data.gameId; M.constraints = data.constraints||[]; M.stats = data.attributeStatistics||null;
    if(E.gameIdInput) E.gameIdInput.value = M.gameId;
    status('Game started. Fetching first person...');
    E.continueBtn.disabled = true;
    E.startBtn.disabled = true; E.resetBtn.disabled = false; E.exportBtn.disabled = false;
    await fetchNext();
  }catch(err){ status('Error: '+err.message); }
}

async function fetchNext(decision){
  if(!M.gameId) return;
  let url = `${API}/decide-and-next?gameId=${M.gameId}`;
  if(decision){ url += `&personIndex=${decision.personIndex}&accept=${decision.accept}`; }
  try{
    const r = await fetch(url); 
    if(!r.ok) {
      // If we get 400, might be game ended or invalid state
      if(r.status === 400) {
        const errorText = await r.text();
        status(`Game error (400): ${errorText}`);
        return;
      }
      throw new Error(r.status);
    }
    const data = await r.json();
    M.admitted = data.admittedCount; M.rejected = data.rejectedCount;
    if(data.status === 'running'){
      // If we just accepted, update counts
      if(decision && decision.accept && M.current){
        for(const [attr,val] of Object.entries(M.current.attributes||{})){
          if(val) M.counts[attr] = (M.counts[attr]||0)+1;
        }
      }
      M.current = data.nextPerson;
      renderAll();
      if(E.autoModeToggle && E.autoModeToggle.checked){
        setTimeout(tryAutoMode, 120);
      }
    } else {
      status(`Game ${data.status}.`);
      M.current = null;
      renderAll();
    }
  }catch(err){ 
    status('Error: '+err.message); 
    console.error('Fetch error:', err);
  }
}

function decide(accept){
  if(!M.current) return;
  const d = { personIndex: M.current.personIndex, accept };
  logEvent(accept? 'ACCEPT':'REJECT', M.current.attributes||{});
  fetchNext(d);
}
function skipPerson(){
  // Skip = reject without logging as decision? We'll treat as reject with flag.
  if(!M.current) return;
  logEvent('SKIP', M.current.attributes||{});
  fetchNext({personIndex: M.current.personIndex, accept:false});
}

function logEvent(type, attrs){
  M.log.push({ts:Date.now(), idx:M.current?.personIndex, type, attrs});
  if(M.log.length>5000) M.log.shift();
  renderLog();
}

function deficit(attr){
  const c = M.constraints.find(c=>c.attribute===attr); if(!c) return 0;
  const have = M.counts[attr]||0; return Math.max(0, c.minCount - have);
}
function deficitRatio(attr){
  const c = M.constraints.find(c=>c.attribute===attr); if(!c || !c.minCount) return 0;
  return deficit(attr)/c.minCount;
}

function detectPhase(){
  // Deficit-based phase detection
  const ratios = M.constraints.map(c=>({a:c.attribute,r:deficitRatio(c.attribute)}));
  const maxRatio = Math.max(0,...ratios.map(r=>r.r));
  const remaining = M.venueSize - M.admitted;
  if(maxRatio>0.6 || (ratios.filter(r=>r.r>0).length>1 && remaining<200)) return 'CRISIS';
  if(M.admitted < 300) return 'EARLY';
  if(remaining > 200) return 'MID';
  return 'LATE';
}

function renderAll(){
  renderConstraints();
  renderPerson();
  renderProgress();
  renderStats();
  renderLog();
  renderOverview();
  updateCharts();
  E.phaseBadge.textContent = detectPhase();
  E.phaseBadge.className = 'badge '+(E.phaseBadge.textContent==='CRISIS'?'need':(E.phaseBadge.textContent==='EARLY'?'':'good'));
  E.acceptBtn.disabled = !M.current;
  E.rejectBtn.disabled = !M.current;
  E.skipBtn.disabled = !M.current;
}

function renderConstraints(){
  const tb = E.constraintsTbl; tb.innerHTML='';
  M.constraints.forEach(c=>{
    const have = M.counts[c.attribute]||0;
    const need = Math.max(0, c.minCount-have);
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${c.attribute}</td><td>${c.minCount}</td><td class="${have>=c.minCount?'good':'need'}">${have}</td><td class="${need? 'need':'good'}">${need}</td>`;
    tb.appendChild(tr);
  });
}

function renderPerson(){
  const box = E.personBox; box.innerHTML='';
  if(!M.current){ box.innerHTML='<em>No person</em>'; return; }
  const attrs = M.current.attributes||{};
  Object.entries(attrs).forEach(([a,v])=>{
    if(!v) return;
    const pill = document.createElement('div');
    const def = deficit(a);
    pill.className = 'attr-pill '+(def>0?'needed':'');
    pill.textContent = a + (def>0? ` (def ${def})`: '');
    box.appendChild(pill);
  });
  // Suggestion
  const sug = computeSuggestion();
  if(E.suggestionBadge){
    E.suggestionBadge.textContent = sug.decision;
    E.suggestionBadge.className = 'badge '+(sug.decision==='ACCEPT'?'good':'need');
    E.suggestionBadge.title = sug.reason;

  }
}

function renderProgress(){
  const wrap = E.progressWrap; wrap.innerHTML='';
  M.constraints.forEach(c=>{
    const have = M.counts[c.attribute]||0;
    const ratio = c.minCount? (have/c.minCount):1;
    const bar = document.createElement('div');
    bar.className = 'progress-bar';
    bar.innerHTML = `<div class="progress-label"><span>${c.attribute}</span><span>${have}/${c.minCount}</span></div><span style="display:block;height:100%;width:${Math.min(100,ratio*100).toFixed(1)}%;" class="${have>=c.minCount?'good':''}"></span>`;
    wrap.appendChild(bar);
  });
}

function renderStats(){
  const g = E.statsGrid; g.innerHTML='';
  if(!M.stats) return;
  const freqs = M.stats.relativeFrequencies||{};
  Object.entries(freqs).sort((a,b)=>a[1]-b[1]).forEach(([a,f])=>{
    const card = document.createElement('div');
    const have = M.counts[a]||0;
    const required = M.constraints.find(c=>c.attribute===a)?.minCount || 0;
    const deficitVal = Math.max(0, required - have);
    card.className='stat-card';
    card.innerHTML = `<div style="font-weight:600">${a}</div><div>freq ${(f*100).toFixed(1)}%</div><div>have ${have}${required? '/'+required:''}</div><div class="${deficitVal? 'need':'good'}">def ${deficitVal}</div>`;
    g.appendChild(card);
  });
}

function renderOverview(){
  if(!E.overviewMetrics) return;
  const remainingSlots = M.venueSize - M.admitted;
  const remainingRejections = M.rejectionBudget - M.rejected;
  const acceptanceRate = M.admitted + M.rejected > 0 ? (M.admitted / (M.admitted + M.rejected))*100 : 0;
  E.overviewMetrics.innerHTML = `
    <div><strong>Capacity</strong><br>${M.admitted}/${M.venueSize}<br><span class="${remainingSlots? 'need':'good'}">${(M.admitted/M.venueSize*100).toFixed(1)}% full</span></div>
    <div><strong>Rejected</strong><br>${M.rejected}<br><span class="${remainingRejections<5000?'need':'good'}">${remainingRejections} left</span></div>
    <div><strong>Accept Rate</strong><br>${acceptanceRate.toFixed(1)}%<br><span>${detectPhase()}</span></div>
  `;
}

function computeSuggestion(){
  if(!M.current) return {decision:'', reason:'No candidate'};
  const attrs = Object.entries(M.current.attributes||{}).filter(([,v])=>v).map(([a])=>a);
  const phase = detectPhase();
  // Rules
  // 1. If any attribute has deficit > 0 AND candidate has it -> lean accept
  const deficitHelps = attrs.filter(a=>deficit(a)>0);
  if(deficitHelps.length){
    // Weighted by rarity
    const freqs = M.stats?.relativeFrequencies||{};
    const rareHit = deficitHelps.find(a=> (freqs[a]||1) < 0.2);
    if(rareHit) return {decision:'ACCEPT', reason:`Rare deficit ${rareHit}`};
    return {decision:'ACCEPT', reason:`Helps deficit ${deficitHelps.join(',')}`};
  }
  // 2. Crisis: reject anything not helping
  if(phase==='CRISIS') return {decision:'REJECT', reason:'Crisis conserve slots'};
  // 3. Early: reject neutral common attributes to reserve capacity
  if(phase==='EARLY'){
    const freqs = M.stats?.relativeFrequencies||{};
    const hasUltra = attrs.find(a=> (freqs[a]||1) < 0.1);
    if(hasUltra) return {decision:'ACCEPT', reason:`Ultra rare ${hasUltra}`};
    return {decision:'REJECT', reason:'Early neutral'};
  }
  // 4. Mid: mild acceptance if not risky
  if(phase==='MID') return {decision:'REJECT', reason:'Hold for deficits'};
  // 5. Late: accept to fill
  if(phase==='LATE') return {decision:'ACCEPT', reason:'Fill capacity'};
  return {decision:'REJECT', reason:'Default'};
}

function initCharts(){
  if(typeof Chart === 'undefined') return;
  if(E.constraintsChart && !M.charts.constraints){
    M.charts.constraints = new Chart(E.constraintsChart.getContext('2d'), {
      type:'bar',
      data:{labels:[], datasets:[{label:'Progress %', data:[], backgroundColor:'#6366f1'}]},
      options:{scales:{y:{beginAtZero:true,max:100}},plugins:{legend:{display:false}}}
    });
  }
  if(E.capacityChart && !M.charts.capacity){
    M.charts.capacity = new Chart(E.capacityChart.getContext('2d'), {
      type:'doughnut',
      data:{labels:['Admitted','Remaining'], datasets:[{data:[0,1], backgroundColor:['#4ade80','#1c1f27']}]},
      options:{cutout:'65%', plugins:{legend:{display:false}}}
    });
  }
}

function updateCharts(){
  if(!M.constraints.length){return;}
  initCharts();
  if(M.charts.constraints){
    M.charts.constraints.data.labels = M.constraints.map(c=>c.attribute);
    M.charts.constraints.data.datasets[0].data = M.constraints.map(c=>{
      const have = M.counts[c.attribute]||0; return c.minCount? (have/c.minCount*100).toFixed(1):100;
    });
    M.charts.constraints.update('none');
  }
  if(M.charts.capacity){
    const admitted = M.admitted; const remaining = Math.max(0, M.venueSize - admitted);
    M.charts.capacity.data.datasets[0].data = [admitted, remaining];
    M.charts.capacity.update('none');
  }
}

function renderLog(){
  const box = E.logBox; if(!box) return;
  if(E.toggleLog.dataset.open==='0'){ box.style.display='none'; return; } else { box.style.display='block'; }
  box.innerHTML = M.log.slice(-250).map(entry=>{
    const attrs = Object.entries(entry.attrs||{}).filter(([,v])=>v).map(([a])=>a).join(',');
    return `<div>[${new Date(entry.ts).toLocaleTimeString()}] #${entry.idx} <strong>${entry.type}</strong> ${attrs}</div>`;
  }).join('');
  box.scrollTop = box.scrollHeight;
}

function exportLog(){
  const blob = new Blob([JSON.stringify({meta:{gameId:M.gameId,admitted:M.admitted,rejected:M.rejected},log:M.log},null,2)],{type:'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'berghain_manual_log_continue_'+(M.gameId||'session')+'.json';
  a.click();
}

function toggleLog(){
  if(E.toggleLog.dataset.open==='1'){E.toggleLog.dataset.open='0';E.toggleLog.textContent='Show';}
  else {E.toggleLog.dataset.open='1';E.toggleLog.textContent='Hide';}
  renderLog();
}
