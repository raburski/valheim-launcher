const $ = id => document.getElementById(id)
const main = document.querySelector('main')
const key = location.hash.slice(1)
const nativeBridge = window.webkit?.messageHandlers?.syncPanel
let state, selected = '', editing = false, connecting = false, waiting = false
let previous = ''

function notice(element, text, kind = '') {
  element.textContent = text
  element.className = kind
}

function choose(name) {
  selected = name
  render()
}

function rowFor(world) {
  const button = document.createElement('button')
  const shared = world.source === 'GitHub'
  const session = shared ? state.remote[world.name] : null
  const version = shared ? session?.number : world.num
  const label = !shared ? '—' : session?.host ? (session.own ? 'Twoja sesja' : session.host)
    : session?.checking ? 'Sprawdzanie…' : session?.unavailable ? 'Brak danych'
    : session?.checked || session?.number ? 'Wolny' : 'Nie sprawdzono'
  const cells = [world.name, world.source, version ? '#' + version : '—', label]
  button.className = 'columns'
  button.setAttribute('aria-pressed', String(selected === world.name))
  button.disabled = state.busy
  for (const text of cells) {
    const cell = document.createElement('span')
    cell.textContent = text
    cell.title = text
    button.append(cell)
  }
  if (label === 'Wolny') button.lastChild.className = 'free'
  button.onclick = () => choose(world.name)
  return button
}

function render() {
  const {repo, busy, error, msg, worlds} = state
  const configuring = !repo || editing
  const kind = error ? 'error' : busy ? 'busy' : ''
  $('startup').hidden = true
  main.hidden = configuring
  $('setup').hidden = !configuring
  $('repoInput').disabled = busy
  $('cancel').hidden = !repo
  for (const button of document.querySelectorAll('button')) button.disabled = busy
  notice($('feedback'), busy || error ? msg : '', kind)
  if (configuring) return

  $('settings').firstElementChild.textContent = repo
  $('settings').title = repo + ' · Zmień repozytorium'
  const world = worlds.find(item => item.name === selected) || worlds[0]
  selected = world?.name || ''
  const shared = world?.source === 'GitHub'
  const session = shared ? state.remote[selected] : null
  const conflict = Boolean(state.confirm && selected === state.target)
  const occupied = Boolean(session?.host)
  const focusList = $('list').contains(document.activeElement)
  $('list').replaceChildren(...worlds.map(rowFor))
  if (focusList) $('list').querySelector('[aria-pressed=true]')?.focus({preventScroll:true})
  $('empty').hidden = Boolean(world) || busy
  $('status').hidden = !shared
  $('status').textContent = session?.unavailable ? 'Sprawdź sesję' : 'Sprawdź zapis'
  $('publish').hidden = world?.source !== 'Lokalnie' || !world.share
  $('finish').hidden = !session?.own
  $('unlock').hidden = !occupied || busy
  $('replace').hidden = !conflict
  $('play').hidden = occupied || conflict
  $('play').textContent = !world ? 'Uruchom Valheim' : shared ? 'Zarezerwuj i graj' : 'Graj'
  $('play').onclick = () => request(!world ? 'new' : shared ? 'host' : 'local')
  $('finish').onclick = () => {
    if (confirm('Wysłać zapis „' + selected + '” i zakończyć sesję?')) request('finish', session.head)
  }
  $('unlock').onclick = () => {
    if (prompt('Na GitHubie pozostanie zapis sprzed sesji. Upewnij się, że host nie ma zmian do wysłania. Wpisz ODBLOKUJ.') === 'ODBLOKUJ')
      request('unlock', session.head)
  }

  const hint = !world || busy ? '' : conflict ? 'Kopia lokalna trafi do archiwum. Gra użyje wersji z GitHuba.'
    : occupied ? 'Rezerwacja: ' + session.host + (session.since ? ' · ' + session.since : '')
    : session?.unavailable ? 'Nie udało się odczytać rezerwacji. Sprawdź sesję lub odśwież listę.'
    : shared ? 'W grze wybierz „' + selected + '”. Dla kilku graczy włącz Start Server. Po wyjściu poczekaj na wysłanie zapisu.'
    : world.source === 'Steam Cloud' ? 'Aby udostępnić świat, przenieś go w grze do zapisów lokalnych, zapisz i odśwież listę.'
    : 'Gra lokalna. Wybierz „' + selected + '” w menu Valheima.'
  $('hint').textContent = hint
  const relevant = busy || error || !state.target || state.target === selected
  notice($('message'), relevant ? msg : '', kind)
}

async function send(payload) {
  if (nativeBridge) return nativeBridge.postMessage(payload)
  const response = await fetch('/', {
    method: 'POST', headers: {'X-Key': key}, body: JSON.stringify(payload)
  })
  if (!response.ok) throw new Error('HTTP ' + response.status)
  return response.json()
}

async function request(a = '', proof = '') {
  if (waiting) return
  waiting = true
  try {
    const result = await send({a, name: selected, proof})
    if (result.failure) throw new Error(result.failure)
    if (connecting && !result.busy) {
      if (result.repo && !result.error) { editing = false; selected = '' }
      connecting = false
    }
    const raw = JSON.stringify(result)
    if (a || raw !== previous) {
      state = result
      render()
      previous = raw
    }
  } catch (error) {
    previous = ''
    connecting = false
    const target = !state ? 'startup' : main.hidden ? 'feedback' : 'message'
    notice($(target), 'Nie udało się połączyć z panelem. ' + error.message, 'error')
  } finally {
    waiting = false
  }
}

$('setup').onsubmit = event => {
  event.preventDefault()
  if (waiting || state.busy) return
  connecting = true
  request('connect', $('repoInput').value.trim())
}
$('settings').onclick = () => {
  editing = true
  $('repoInput').value = state.repo
  render()
  $('repoInput').select()
}
$('cancel').onclick = () => { editing = false; render() }
$('refresh').onclick = () => request('refresh')
$('status').onclick = () => request('status')
$('join').onclick = () => request('join')
$('publish').onclick = () => {
  if (confirm('Udostępnić „' + selected + '” wszystkim osobom z dostępem do ' + state.repo + '?')) request('publish')
}
$('replace').onclick = () => {
  if (confirm('Zachować kopię lokalną i pobrać „' + selected + '” z GitHuba?')) request('host', state.confirm)
}
request()
setInterval(() => request(), 1500)
