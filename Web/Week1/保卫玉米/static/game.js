const els = {
  wave: document.querySelector('#wave'),
  hpLabel: document.querySelector('#hpLabel'), hpText: document.querySelector('#hpText'),
  hpFill: document.querySelector('#hpFill'), enemyName: document.querySelector('#enemyName'),
  enemyArt: document.querySelector('#enemyArt'), enemyUnit: document.querySelector('#enemyUnit'),
  coreUnit: document.querySelector('.core-unit'), battlefield: document.querySelector('#battlefield'),
  start: document.querySelector('#startButton'), fire: document.querySelector('#fireButton'),
  startLabel: document.querySelector('#startButton span'),
  log: document.querySelector('#combatLog'), shot: document.querySelector('#shot'),
  flagOutput: document.querySelector('#flagOutput'), flagText: document.querySelector('#flagText'),
  armorText: document.querySelector('#armorText'), moveText: document.querySelector('#moveText'),
  threatText: document.querySelector('#threatText')
};

let battle = null;
let busy = false;
let polling = false;
let pollTimer = null;

const enemyNames = {
  worm: '热浪',
  beetle: '黄油锅',
  boss: '爆米花机'
};

function kitchenMessage(message = '') {
  return message
    .replaceAll('第一波目标进入射程。敌人正在逼近玉米核心！', '热源进入台面。小玉米正在升温！')
    .replaceAll('玉米炮命中', '冷却泡泡命中')
    .replaceAll('造成', '降低')
    .replaceAll('点伤害', '点热量')
    .replaceAll('目标清除。警报：侦察蠕虫 正在接近！', '热源清除。警报：热浪正在靠近！')
    .replaceAll('目标清除。警报：装甲甲虫 正在接近！', '热源清除。警报：黄油锅正在靠近！')
    .replaceAll('目标清除。警报：收割者 BOSS 正在接近！', '热源清除。警报：爆米花机正在启动！')
    .replaceAll('敌人突破防线，玉米核心已失守。重新部署后再试。', '热量突破台面，小玉米已经爆开。重新接管救援台后再试。')
    .replaceAll('收割者已摧毁，玉米核心安全！', '爆米花机已关停，小玉米安全！')
    .replaceAll('弹药耗尽，玉米炮无法继续发射！敌人仍在逼近。', '冷却剂耗尽，喷头无法继续工作！危险源仍在靠近。');
}

function positionEnemy(approach) {
  const fieldRect = els.battlefield.getBoundingClientRect();
  const coreRect = els.coreUnit.getBoundingClientRect();
  const enemyRect = els.enemyUnit.getBoundingClientRect();
  const startCenter = fieldRect.width * 0.82;
  const collisionCenter = coreRect.right - fieldRect.left + enemyRect.width / 2;
  const enemyCenter = startCenter - Math.max(0, Math.min(1, approach)) * (startCenter - collisionCenter);
  els.enemyUnit.style.left = `${enemyCenter}px`;
}

function render(next) {
  const oldWave = battle?.wave;
  const waveChanged = oldWave !== undefined && oldWave !== next.wave;
  if (waveChanged) {
    els.enemyUnit.classList.add('wave-reset');
  }
  battle = next;
  els.wave.textContent = `${String(next.wave).padStart(2, '0')} / ${String(next.total_waves).padStart(2, '0')}`;
  const displayName = enemyNames[next.sprite] || next.enemy;
  els.hpLabel.textContent = displayName;
  els.enemyName.textContent = displayName;
  els.hpText.textContent = `${next.hp} / ${next.max_hp}`;
  els.hpFill.style.width = `${Math.max(0, next.hp / next.max_hp * 100)}%`;
  els.enemyUnit.classList.remove('worm', 'beetle', 'boss');
  els.enemyUnit.classList.add(next.sprite);
  els.enemyArt.className = `hazard-art ${next.sprite}`;
  els.enemyArt.setAttribute('aria-label', displayName);
  positionEnemy(next.approach);
  if (els.armorText) els.armorText.textContent = next.sprite === 'boss' ? 'BOILING' : next.sprite === 'beetle' ? 'HOT' : 'WARM';
  if (els.moveText) els.moveText.textContent = `${Math.round(Math.max(0, Math.min(1, next.approach)) * 100)}%`;
  if (els.threatText) els.threatText.textContent = next.status === 'fighting' ? (next.approach > 0.72 ? 'POPPING' : 'RISING') : next.status.toUpperCase();
  els.battlefield.dataset.status = next.status;
  els.enemyUnit.classList.toggle('collision', next.status === 'defeat' && next.approach >= 1);
  els.coreUnit.classList.toggle('fallen', next.status === 'defeat' && next.approach >= 1);
  els.fire.disabled = busy || next.status !== 'fighting' || !next.has_ammo;
  els.startLabel.textContent = next.status === 'fighting' ? '重新接管' : '再次接管';
  if (waveChanged) {
    void els.enemyUnit.offsetWidth;
    els.enemyUnit.classList.remove('wave-reset');
    els.enemyUnit.classList.add('spawn');
    setTimeout(() => els.enemyUnit.classList.remove('spawn'), 260);
  }
}

function trackApproach() {
  clearInterval(pollTimer);
  pollTimer = setInterval(refreshState, 250);
}

async function refreshState() {
  if (busy || polling || !battle || battle.status !== 'fighting') return;
  polling = true;
  try {
    const data = await request('/api/state');
    const previousStatus = battle.status;
    render(data.battle);
    if (previousStatus !== data.battle.status) log(data.message, 'error');
  } catch (error) {
    if (error.data?.battle) {
      render(error.data.battle);
      log(error.data.message || '战斗已经结束。', 'error');
    }
  } finally {
    polling = false;
  }
}

function log(message, type = '') {
  const tag = document.createElement('span');
  tag.textContent = type === 'error' ? 'ALERT' : 'SYSTEM';
  els.log.replaceChildren(tag, document.createTextNode(` ${kitchenMessage(message)}`));
  els.log.className = `combat-log ${type}`;
}

async function request(path, options = {}) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error || `HTTP_${response.status}`);
    error.data = data;
    throw error;
  }
  return data;
}

els.start.addEventListener('click', async () => {
  if (busy) return;
  busy = true;
  els.start.disabled = true;
  els.fire.disabled = true;
  els.flagOutput.classList.add('hidden');
  log('正在接管厨房救援台……');
  try {
    const data = await request('/api/start', {method: 'POST'});
    render(data.battle);
    log(data.message);
    trackApproach();
  } catch (error) {
    log(`接管失败：${error.message}`, 'error');
  } finally {
    busy = false;
    els.start.disabled = false;
    if (battle) render(battle);
  }
});

els.fire.addEventListener('click', async () => {
  if (busy || !battle) return;
  busy = true;
  els.fire.disabled = true;
  els.shot.classList.remove('firing');
  void els.shot.offsetWidth;
  els.shot.classList.add('firing');
  log('冷却喷头加压，准备发射泡泡……');
  try {
    const data = await request('/api/fire', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({damage: battle.default_damage})
    });
    render(data.battle);
    els.enemyUnit.classList.remove('hit');
    void els.enemyUnit.offsetWidth;
    els.enemyUnit.classList.add('hit');
    setTimeout(() => els.enemyUnit.classList.remove('hit'), 260);
    log(data.message, data.battle.status === 'defeat' ? 'error' : '');
    if (data.flag) {
      els.flagText.textContent = data.flag;
      els.flagOutput.classList.remove('hidden');
    }
  } catch (error) {
    if (error.data?.battle) {
      render(error.data.battle);
      log(error.data.message || '降温已经结束。', 'error');
    } else {
      log(`降温错误：${error.message}`, 'error');
    }
  } finally {
    busy = false;
    if (battle) render(battle);
  }
});

(async function restoreBattle() {
  try {
    const data = await request('/api/state');
    render(data.battle);
    log(data.message, data.battle.status === 'defeat' ? 'error' : '');
    if (data.battle.status === 'fighting') trackApproach();
  } catch (_error) {
    // No battle has been deployed in this session yet.
  }
})();

window.addEventListener('resize', () => {
  if (battle) positionEnemy(battle.approach);
});
