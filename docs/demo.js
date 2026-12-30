// A single, fictional walkthrough. All state disappears on reload.
const byId = (id) => document.getElementById(id)
const steps = [...document.querySelectorAll('.step')]
const progress = [...document.querySelectorAll('li')]
let stage = 0
let hold = false
let amount = null
function show(n) {
  stage = n
  steps.forEach((el, index) => {
    el.hidden = index !== n
  })
  progress.forEach((el, index) => {
    if (index === Math.min(n, 3)) el.setAttribute('aria-current', 'step')
    else el.removeAttribute('aria-current')
  })
  steps[n].querySelector('h2').focus({ preventScroll: true })
  document.querySelector('.work').scrollIntoView({ block: 'nearest' })
}
function note(id, value) {
  byId(id).textContent = value
}
function bind(id, fn) {
  byId(id).addEventListener('click', fn)
}
bind('other', () =>
  note(
    'wrong',
    'Same buyer, different order. NB-1042 belongs to the distribution center. Check the invitation again.',
  ),
)
bind('right', () => show(1))
bind('date', () => {
  hold = false
  byId('ask').setAttribute('aria-pressed', 'false')
  note('dateState', 'Check evidence')
  note(
    'dateNote',
    'The buyer confirmed signing only. The purchase order date is missing. Ask for clarification to keep the date out of this update.',
  )
  note('message', '')
})
bind('ask', () => {
  hold = true
  byId('ask').setAttribute('aria-pressed', 'true')
  note('dateState', 'On hold')
  note('dateNote', 'Unsent draft — When do you expect to issue the purchase order?')
  note('message', '')
})
function choose(yes) {
  amount = yes
  note('moneyState', yes ? 'Approved' : 'Excluded')
  byId('approve').setAttribute('aria-pressed', String(yes))
  byId('leave').setAttribute('aria-pressed', String(!yes))
  note('message', '')
}
bind('approve', () => choose(true))
bind('leave', () => choose(false))
bind('review', () => {
  if (!hold) return note('message', 'Resolve the missing purchase order date before continuing.')
  if (amount === null) return note('message', 'Choose what to do with the amount.')
  note('planTitle', amount ? 'Review the update' : 'No update to apply')
  byId('plan').hidden = byId('apply').hidden = !amount
  byId('held').hidden = amount
  show(2)
})
bind('back', () => show(1))
bind('apply', () => {
  if (stage === 2 && hold && amount) show(byId('lost').checked ? 3 : 4)
})
bind('check', () => show(4))
bind('replay', () =>
  note('proof', 'Same demo receipt O06-01. The record is still at v2. No second change was made.'),
)
function reset() {
  hold = false
  amount = null
  byId('lost').checked = false
  document
    .querySelectorAll('[aria-pressed]')
    .forEach((b) => b.setAttribute('aria-pressed', 'false'))
  for (const id of ['wrong', 'dateNote', 'message', 'proof']) note(id, '')
  for (const id of ['moneyState', 'dateState']) note(id, 'Pending')
  show(0)
  window.scrollTo(0, 0)
}
bind('again', reset)
bind('reset', reset)
