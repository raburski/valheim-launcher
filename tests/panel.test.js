// Exercise rendering and bridge requests with a small in-memory DOM.
const assert = require('node:assert/strict')
const vm = require('node:vm')
const fs = require('node:fs')
const path = require('node:path')
const nodes = new Map()
function element() {
  return {
    firstElementChild: {}, children: [], contains: () => false, select() {},
    setAttribute(k, v) { this[k] = v },
    append(cell) { this.children.push(cell); this.lastChild = cell },
    replaceChildren(...rows) { this.children = rows }
  }
}
function get(id) {
  if (!nodes.has(id)) nodes.set(id, element())
  return nodes.get(id)
}
const document = {
  getElementById: get, querySelector: get, createElement: element, querySelectorAll: () => []
}
let poll, request
const state = {repo:'', worlds:[], remote:{}, msg:'', busy:false}
const syncPanel = {postMessage(payload) { request = payload; return structuredClone(state) }}
const context = vm.createContext({
  document, window:{webkit:{messageHandlers:{syncPanel}}}, location:{hash:''},
  setInterval(callback){poll = callback}, confirm:()=>true, prompt:()=>null
})
vm.runInContext(fs.readFileSync(path.join(__dirname,'../src/panel.js'),'utf8'),context)
const tick = () => new Promise(resolve=>setImmediate(resolve))
async function test() {
  await tick()
  assert.equal(get('setup').hidden,false)
  state.repo='group/save'
  get('repoInput').value=state.repo
  get('setup').onsubmit({preventDefault(){}})
  await tick()
  assert.equal(request.a,'connect')
  assert.equal(get('empty').hidden,false)
  state.worlds=[{name:'Coast',source:'GitHub'}, {name:'Hill',source:'Lokalnie',share:true}]
  await poll()
  assert.equal(get('list').children.length,2)
  assert.equal(get('play').textContent,'Zarezerwuj i graj')
  state.remote.Coast={host:'Alex',own:true,number:'37',head:'abc'}
  await poll()
  assert.equal(get('play').hidden,true)
  assert.equal(get('finish').hidden,false)
  get('finish').onclick()
  await tick()
  assert.equal(request.proof,'abc')
  get('list').children[1].onclick()
  assert.equal(get('publish').hidden,false)
  assert.equal(get('unlock').hidden,true)
  get('play').onclick()
  await tick()
  assert.equal(request.a,'local')
  assert.equal(request.name,'Hill')
  get('settings').onclick()
  assert.equal(get('cancel').hidden,false)
  console.log('OK: setup, empty list, shared session, recovery, local world, settings')
}
test().catch(error=>{console.error(error);process.exitCode=1})
